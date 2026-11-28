import { useEffect, useRef, useState } from 'react'
import { analyze } from '../api.js'
import { VERDICT_TONE, pct, usd } from '../format.js'

const KEY = 'ticklist.watchlist'
const DEFAULT = ['AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMZN']
// чем меньше число, тем выше строка: сначала сигналы на покупку
const ORDER = { BUY: 0, CHECK_HALAL: 1, WAIT_RR: 2, WAIT_MARKET: 3, WAIT_ENTRY: 4, WAIT_TREND: 5, SKIP_WEAK: 6, NOT_HALAL: 7 }

function load() {
  try {
    const v = JSON.parse(localStorage.getItem(KEY))
    if (Array.isArray(v) && v.every((x) => typeof x === 'string')) return v
  } catch {
    /* хранилище недоступно — берём список по умолчанию */
  }
  return DEFAULT
}

function save(list) {
  try {
    localStorage.setItem(KEY, JSON.stringify(list))
  } catch {
    /* не страшно: список останется до перезагрузки страницы */
  }
}

function distance(d) {
  const { levels, price } = d
  if (levels.support && price >= levels.support) return `+${((price / levels.support - 1) * 100).toFixed(1)}% над ${usd(levels.support)}`
  if (levels.support) return `ниже поддержки ${usd(levels.support)}`
  return '—'
}

export default function Watchlist({ goal, capital, onOpen }) {
  const [tickers, setTickers] = useState(load)
  const [rows, setRows] = useState({})
  const [input, setInput] = useState('')
  const started = useRef(new Set())

  useEffect(() => {
    save(tickers)
    let cancelled = false
    const queue = tickers.filter((t) => !started.current.has(`${t}|${goal}|${capital}`))
    queue.forEach((t) => started.current.add(`${t}|${goal}|${capital}`))
    // не больше двух запросов одновременно, чтобы не перегружать Yahoo
    const worker = async () => {
      while (queue.length && !cancelled) {
        const t = queue.shift()
        setRows((r) => ({ ...r, [t]: { loading: true } }))
        try {
          const data = await analyze(t, { goal, capital, demo: false })
          if (!cancelled) setRows((r) => ({ ...r, [t]: { data } }))
        } catch (e) {
          if (!cancelled) setRows((r) => ({ ...r, [t]: { error: e.message } }))
        }
      }
    }
    worker()
    worker()
    return () => {
      cancelled = true
      queue.forEach((t) => started.current.delete(`${t}|${goal}|${capital}`))
    }
  }, [tickers, goal, capital])

  const add = (e) => {
    e.preventDefault()
    const t = input.trim().toUpperCase()
    if (/^[A-Z0-9][A-Z0-9.\-]{0,9}$/.test(t) && !tickers.includes(t)) setTickers([...tickers, t])
    setInput('')
  }
  const remove = (t) => {
    setTickers(tickers.filter((x) => x !== t))
    started.current.forEach((k) => k.startsWith(`${t}|`) && started.current.delete(k))
  }

  const sorted = [...tickers].sort((a, b) => {
    const oa = ORDER[rows[a]?.data?.verdict.code] ?? 9
    const ob = ORDER[rows[b]?.data?.verdict.code] ?? 9
    return oa - ob || a.localeCompare(b)
  })

  return (
    <section className="panel watch">
      <div className="watch-head">
        <div>
          <h1>Список наблюдения</h1>
          <p className="muted small">Сначала акции с сигналом. Клик по строке открывает полный анализ.</p>
        </div>
        <form onSubmit={add} className="watch-add">
          <input
            className="mono"
            value={input}
            onChange={(e) => setInput(e.target.value.toUpperCase())}
            placeholder="Тикер"
            aria-label="Добавить тикер"
            maxLength={10}
          />
          <button type="submit" disabled={!input.trim()}>Добавить</button>
        </form>
      </div>
      <div className="watch-scroll">
        <table>
          <thead>
            <tr>
              <th>Тикер</th>
              <th>Вердикт</th>
              <th className="num">Цена</th>
              <th className="num">Бизнес</th>
              <th className="num">Техника</th>
              <th>Фаза</th>
              <th>До поддержки</th>
              <th>Халяль</th>
              <th aria-label="Удалить" />
            </tr>
          </thead>
          <tbody>
            {sorted.map((t) => {
              const row = rows[t] || { loading: true }
              const d = row.data
              const halal = d?.sections.fundamental.find((c) => c.id === 'halal')
              return (
                <tr key={t}>
                  <td>
                    <button type="button" className="link mono" onClick={() => onOpen(t)}>{t}</button>
                    {d && <div className="muted small">{d.name}</div>}
                  </td>
                  {row.loading && <td colSpan="7" className="muted">считаю…</td>}
                  {row.error && <td colSpan="7" className="c-red">{row.error}</td>}
                  {d && (
                    <>
                      <td><span className={`chip ${VERDICT_TONE[d.verdict.code] || 'wait'}`}>{d.verdict.title}</span></td>
                      <td className="num mono">{usd(d.price)}</td>
                      <td className="num mono">{pct(d.scores.fundamental)}</td>
                      <td className="num mono">{pct(d.scores.technical)}</td>
                      <td>{d.levels.phase ?? '—'}</td>
                      <td className="mono small">{distance(d)}</td>
                      <td className={halal?.status === 'pass' ? 'c-green' : halal?.status === 'fail' ? 'c-red' : 'muted'}>
                        {halal?.status === 'pass' ? 'да' : halal?.status === 'fail' ? 'нет' : 'проверь'}
                      </td>
                    </>
                  )}
                  <td>
                    <button type="button" className="x" onClick={() => remove(t)} aria-label={`Удалить ${t}`}>✕</button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {tickers.length === 0 && <p className="muted">Список пуст — добавь тикер.</p>}
    </section>
  )
}
