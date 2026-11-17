import { useEffect, useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import './App.css'

type Member = { id: string; name: string; paid: Record<string, boolean> }
type Expense = { id: string; date: string; title: string; amount: number }
type State = { fee: number; members: Member[]; expenses: Expense[] }

const KEY = 'friends-dues-v1'
const uid = () => Math.random().toString(36).slice(2, 9)
const won = (n: number) => n.toLocaleString('ko-KR') + '원'
const thisMonth = () => new Date().toISOString().slice(0, 7)

const initial: State = {
  fee: 20000,
  members: ['민수', '지연', '준호'].map((name) => ({ id: uid(), name, paid: {} })),
  expenses: [],
}

function load(): State {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) return JSON.parse(raw) as State
  } catch {
    /* ignore */
  }
  return initial
}

function shiftMonth(m: string, d: number) {
  const [y, mo] = m.split('-').map(Number)
  const dt = new Date(y, mo - 1 + d, 1)
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, '0')}`
}

export default function App() {
  const [s, setS] = useState<State>(load)
  const [month, setMonth] = useState(thisMonth)
  const [newName, setNewName] = useState('')
  const [exTitle, setExTitle] = useState('')
  const [exAmount, setExAmount] = useState('')

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(s))
    } catch {
      /* ignore */
    }
  }, [s])

  const stats = useMemo(() => {
    const collected = s.members.reduce(
      (sum, m) => sum + Object.values(m.paid).filter(Boolean).length * s.fee,
      0,
    )
    const spent = s.expenses.reduce((sum, e) => sum + e.amount, 0)
    const paidNow = s.members.filter((m) => m.paid[month]).length
    return { collected, spent, balance: collected - spent, paidNow }
  }, [s, month])

  const togglePaid = (id: string) =>
    setS((p) => ({
      ...p,
      members: p.members.map((m) =>
        m.id === id ? { ...m, paid: { ...m.paid, [month]: !m.paid[month] } } : m,
      ),
    }))

  const addMember = () => {
    const name = newName.trim()
    if (!name) return
    setS((p) => ({ ...p, members: [...p.members, { id: uid(), name, paid: {} }] }))
    setNewName('')
  }

  const addExpense = () => {
    const amount = Number(exAmount)
    if (!exTitle.trim() || !(amount > 0)) return
    setS((p) => ({
      ...p,
      expenses: [
        { id: uid(), date: new Date().toISOString().slice(0, 10), title: exTitle.trim(), amount },
        ...p.expenses,
      ],
    }))
    setExTitle('')
    setExAmount('')
  }

  const total = s.members.length

  return (
    <main className="dues">
      <header>
        <h1>🍻 친구 모임 회비</h1>
        <p className="sub">월 회비를 확인하고 지출을 기록해요</p>
      </header>

      <section className="cards">
        <div className="card">
          <span>모인 회비</span>
          <b>{won(stats.collected)}</b>
        </div>
        <div className="card">
          <span>지출</span>
          <b>{won(stats.spent)}</b>
        </div>
        <div className={`card ${stats.balance < 0 ? 'neg' : 'pos'}`}>
          <span>잔액</span>
          <b>{won(stats.balance)}</b>
        </div>
      </section>

      <section className="panel">
        <div className="row between">
          <div className="row">
            <button onClick={() => setMonth(shiftMonth(month, -1))} aria-label="이전 달">‹</button>
            <h2>{month.replace('-', '년 ')}월</h2>
            <button onClick={() => setMonth(shiftMonth(month, 1))} aria-label="다음 달">›</button>
          </div>
          <label className="row small">
            월 회비
            <input
              type="number"
              value={s.fee}
              min={0}
              step={1000}
              onChange={(e) => setS((p) => ({ ...p, fee: Number(e.target.value) || 0 }))}
            />
          </label>
        </div>

        <div className="progress" aria-label="납부 현황">
          <motion.div
            animate={{ width: total ? `${(stats.paidNow / total) * 100}%` : 0 }}
            transition={{ type: 'spring', stiffness: 120, damping: 20 }}
          />
        </div>
        <p className="small">
          {stats.paidNow} / {total}명 납부 · 미납 {total - stats.paidNow}명
        </p>

        <ul className="list">
          <AnimatePresence initial={false}>
            {s.members.map((m) => (
              <motion.li
                key={m.id}
                layout
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
              >
                <label className="row grow">
                  <input type="checkbox" checked={!!m.paid[month]} onChange={() => togglePaid(m.id)} />
                  <span className={m.paid[month] ? 'done' : ''}>{m.name}</span>
                </label>
                <span className={`badge ${m.paid[month] ? 'ok' : 'no'}`}>
                  {m.paid[month] ? '납부' : '미납'}
                </span>
                <button
                  className="ghost"
                  aria-label={`${m.name} 삭제`}
                  onClick={() =>
                    confirm(`${m.name}님을 삭제할까요?`) &&
                    setS((p) => ({ ...p, members: p.members.filter((x) => x.id !== m.id) }))
                  }
                >
                  ✕
                </button>
              </motion.li>
            ))}
          </AnimatePresence>
        </ul>

        <form className="row" onSubmit={(e) => (e.preventDefault(), addMember())}>
          <input className="grow" placeholder="멤버 이름" value={newName} onChange={(e) => setNewName(e.target.value)} />
          <button type="submit">추가</button>
        </form>
      </section>

      <section className="panel">
        <h2>지출 내역</h2>
        <form className="row" onSubmit={(e) => (e.preventDefault(), addExpense())}>
          <input className="grow" placeholder="내용 (예: 12월 회식)" value={exTitle} onChange={(e) => setExTitle(e.target.value)} />
          <input type="number" placeholder="금액" value={exAmount} onChange={(e) => setExAmount(e.target.value)} />
          <button type="submit">기록</button>
        </form>
        <ul className="list">
          {s.expenses.length === 0 && <li className="small">아직 지출이 없어요</li>}
          {s.expenses.map((e) => (
            <li key={e.id}>
              <span className="small">{e.date}</span>
              <span className="grow">{e.title}</span>
              <b>-{won(e.amount)}</b>
              <button
                className="ghost"
                aria-label="지출 삭제"
                onClick={() => setS((p) => ({ ...p, expenses: p.expenses.filter((x) => x.id !== e.id) }))}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
