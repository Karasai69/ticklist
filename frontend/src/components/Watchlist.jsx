import { useEffect, useState } from 'react'
import TickerTable from './TickerTable.jsx'
import { loadWatchlist, saveWatchlist, sortByVerdict, useAnalyses } from '../useAnalyses.js'

export default function Watchlist({ goal, capital, onOpen }) {
  const [tickers, setTickers] = useState(loadWatchlist)
  const [input, setInput] = useState('')
  const { rows, forget } = useAnalyses(tickers, goal, capital)

  useEffect(() => saveWatchlist(tickers), [tickers])

  const add = (e) => {
    e.preventDefault()
    const t = input.trim().toUpperCase()
    if (/^[A-Z0-9][A-Z0-9.\-]{0,9}$/.test(t) && !tickers.includes(t)) setTickers([...tickers, t])
    setInput('')
  }
  const remove = (t) => {
    setTickers(tickers.filter((x) => x !== t))
    forget(t)
  }

  return (
    <section className="panel watch">
      <div className="watch-head">
        <div>
          <h1>Список наблюдения</h1>
          <p className="muted small">Сначала акции с сигналом. Клик по тикеру открывает полный анализ.</p>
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
      <TickerTable
        tickers={sortByVerdict(tickers, rows)}
        rows={rows}
        onOpen={onOpen}
        action={(t) => (
          <button type="button" className="x" onClick={() => remove(t)} aria-label={`Удалить ${t}`}>✕</button>
        )}
      />
      {tickers.length === 0 && <p className="muted">Список пуст — добавь тикер.</p>}
    </section>
  )
}
