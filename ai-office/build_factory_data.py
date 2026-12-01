#!/usr/bin/env python3
"""QC 대시보드 HTML 안에 들어 있는 '각 부서 작업자 개별 모니터링' 데이터(window.__EMBEDDED_WORKER_MONITOR_DATA__)를
   읽어 AI 봉제공장 화면용 factory_data.js 로 요약한다. (대시보드의 집계 규칙을 그대로 따름)
   사용:  python3 build_factory_data.py "QC_Dashboard_CBUS_2026_1130.html"
   → 같은 폴더에 factory_data.js 생성. 대시보드를 새로 받으면 다시 실행하면 된다."""
import json, re, sys, os, collections as C

SRC = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'factory_data.js')
KEY = 'window.__EMBEDDED_WORKER_MONITOR_DATA__ = '
START = '2026-11-07'                        # 대시보드: 이 날짜부터의 자료만 사용
HC = {'Washing QC': 40, 'Vacuum': 14, 'Iron': 104, 'Folding': 59, 'Spec QC': 18}   # 대시보드의 정원(HC) 값
LINE_DEPTS = ('End Line', 'Final')

s = open(SRC, encoding='utf-8', errors='replace').read()
i = s.index(KEY) + len(KEY)
d, _ = json.JSONDecoder().raw_decode(s, i)
TH = d.get('threshold', 0.003)
rows = [r for r in d['rows'] if not r.get('dup') and r.get('date') and r['date'] >= START]

OKW = re.compile(r'^(?:ok|pass|good|none|n/a|na)$', re.I)
def reason_names(r):
    out = []
    for x in r.get('reasons') or []:
        x = str(x).strip()
        x = re.sub(r'\s*[|(]?\s*\d+\s*pcs?\.?\)?\s*$', '', x, flags=re.I).strip(' |-,')
        if not x or x.isdigit() or OKW.match(x) or not re.search(r'[A-Za-zÀ-ɏក-៿가-힯]', x):
            continue
        out.append(x[:1].upper() + x[1:])
    return out

def line_no(r):
    t = str(r.get('table') or '').strip()
    if not t:
        m = re.match(r'^\s*([^/\s,\-]+)', str(r.get('worker') or ''))
        t = m.group(1) if m else ''
    return str(int(t)) if t.isdigit() else t

def num(v): return v if isinstance(v, (int, float)) else None

def agg(list_):
    I = D = 0
    for r in list_:
        if num(r.get('inspect')) is not None and num(r.get('defect')) is not None:
            I += r['inspect']; D += r['defect']
    return I, D

out = {'generated_at': d.get('generated_at'), 'threshold': TH, 'from': START,
       'to': max(r['date'] for r in rows), 'depts': {}, 'lines': {}}

for dept, hc in HC.items():
    rs = [r for r in rows if r['dept'] == dept]
    by = C.defaultdict(list)
    for r in rs:
        w = str(r.get('worker') or '')
        if re.search(r'[0-9A-Za-z]', w): by[w].append(r)
    workers = []
    for w, L in by.items():
        I, D = agg(L)
        rate = D / I if I > 0 else None
        rc = C.Counter(n for r in L for n in reason_names(r))
        tabs = C.Counter(str(r.get('table')) for r in L if str(r.get('table') or '').strip())
        workers.append({'id': w, 'insp': I, 'def': D, 'rate': rate,
                        'res': None if rate is None else ('PASS' if rate < TH else 'FAIL'),
                        'audits': len({r.get('file') or r['date'] + r['time'] for r in L}),
                        'days': sorted({r['date'] for r in L}),
                        'table': tabs.most_common(1)[0][0] if tabs else None,
                        'reasons': [k for k, _ in rc.most_common(3)]})
    I, D = agg(rs)
    days = sorted({r['date'] for r in rs})
    daily = {}
    for dy in days:
        dr = [r for r in rs if r['date'] == dy]
        ws = {str(r['worker']) for r in dr if re.search(r'[0-9A-Za-z]', str(r.get('worker') or ''))}
        i2, d2 = agg(dr)
        daily[dy] = {'audited': len(ws), 'insp': i2, 'def': d2, 'sheets': len({r.get('file') or r['date'] + r['time'] for r in dr})}
    out['depts'][dept] = {'hc': hc, 'audited': len(workers), 'insp': I, 'def': D,
                          'rate': D / I if I > 0 else None, 'daily': daily,
                          'pass': sum(1 for w in workers if w['res'] == 'PASS'),
                          'fail': sum(1 for w in workers if w['res'] == 'FAIL'),
                          'workers': sorted(workers, key=lambda w: (w['table'] is None, int(w['table']) if (w['table'] or '').isdigit() else 0, w['id']))}

for dept in LINE_DEPTS:
    by = C.defaultdict(list)
    for r in rows:
        if r['dept'] == dept:
            ln = line_no(r)
            if ln: by[ln].append(r)
    lines = []
    for ln, L in by.items():
        I, D = agg(L)
        rate = D / I if I > 0 else None
        rc = C.Counter(n for r in L for n in reason_names(r))
        lines.append({'line': ln, 'insp': I, 'def': D, 'rate': rate,
                      'res': None if rate is None else ('PASS' if rate < TH else 'FAIL'),
                      'audits': len({r.get('file') or r['date'] + r['time'] for r in L}),
                      'reasons': [k for k, _ in rc.most_common(3)]})
    lines.sort(key=lambda x: (not x['line'].isdigit(), int(x['line']) if x['line'].isdigit() else 0, x['line']))
    out['lines'][dept] = lines

# ---- 라인별 아웃풋(Daily Output & B.E.P): 가장 최근 일자 + 최근 영업일 이력 ----
K2 = 'window.__EMBEDDED_LINE_OUTPUT_DATA__ = '
j = s.find(K2)
out['output'] = None
if j >= 0:
    lo, _ = json.JSONDecoder().raw_decode(s, j + len(K2))
    dr = lo.get('daily_records') or {}
    days = sorted(dr)
    if days:
        last = days[-1]
        lines = {}
        for r in dr[last]:
            ln = str(r.get('line', '')).strip()
            if not ln.isdigit(): continue
            hist = []
            for dy in days[-6:]:
                for q in dr[dy]:
                    if str(q.get('line')) == ln:
                        hist.append({'date': dy, 'target': q.get('target'), 'actual': q.get('actual'), 'rate': q.get('rate')})
            lines[str(int(ln))] = {'style': r.get('style'), 'item': r.get('item_id'), 'buyer': r.get('buyer'),
                                   'target': r.get('target'), 'actual': r.get('actual'), 'rate': r.get('rate'),
                                   'hourT': r.get('hourly_target'), 'hourA': r.get('hourly_actual'),
                                   'balance': r.get('balance'), 'bep': r.get('bep_pct'), 'hist': hist}
        out['output'] = {'date': last, 'lines': lines}

with open(OUT, 'w', encoding='utf-8') as f:
    f.write('window.FACTORY_DATA=' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n')
print('wrote', OUT, os.path.getsize(OUT), 'bytes')
for k, v in out['depts'].items():
    print(k, 'HC', v['hc'], 'audited', v['audited'], 'PASS', v['pass'], 'FAIL', v['fail'], 'insp', v['insp'], 'def', v['def'])
for k, v in out['lines'].items():
    print(k, 'lines', [x['line'] for x in v])
print('output', out['output'] and (out['output']['date'], len(out['output']['lines'])))
