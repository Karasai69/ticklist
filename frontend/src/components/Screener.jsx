import { useMemo, useState } from 'react'
import TickerTable from './TickerTable.jsx'
import { loadWatchlist, saveWatchlist, sortByVerdict, useAnalyses } from '../useAnalyses.js'

// Крупные компании из разных секторов. Банки не включены: к ним чек-лист не подходит.
const UNIVERSE = [
  'AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMZN', 'META', 'TSLA', 'AVGO', 'AMD', 'ORCL',
  'ADBE', 'CRM', 'CSCO', 'QCOM', 'TXN', 'INTU', 'NOW', 'AMAT', 'MU', 'LRCX',
  'KLAC', 'PANW', 'ANET', 'ASML', 'TSM', 'NFLX', 'LLY', 'JNJ', 'MRK', 'ABBV',
  'PFE', 'TMO', 'ABT', 'ISRG', 'UNH', 'COST', 'WMT', 'PG', 'KO', 'PEP',
  'MCD', 'NKE', 'HD', 'LOW', 'SBUX', 'XOM', 'CVX', 'CAT', 'GE', 'HON',
]
const FILTERS = [
  ['all', 'Все'],
  ['signal', 'С сигналом'],
  ['strong', 'Сильный бизнес'],
]
const SIGNAL = new Set(['BUY', 'CHECK_HALAL', 'WAIT_RR', 'WAIT_MARKET', 'WAIT_ENTRY'])

export default function Screener({ goal, capital, onOpen }) {
  const [running, setRunning] = useState(false)
  const [filter, setFilter] = useState('all')
  const [watch, setWatch] = useState(loadWatchlist)
  const { rows } = useAnalyses(UNIVERSE, goal, capital, running)

  const done = UNIVERSE.filter((t) => rows[t]?.data || rows[t]?.error).length
  const failed = UNIVERSE.filter((t) => rows[t]?.error).length
  const shown = useMemo(() => {
    const ready = UNIVERSE.filter((t) => rows[t])
    const list = ready.filter((t) => {
      const d = rows[t].data
      if (filter === 'all') return true
      if (!d) return false
      return filter === 'signal' ? SIGNAL.has(d.verdict.code) : (d.scores.fundamental ?? 0) >= d.settings.fund_threshold
    })
    return sortByVerdict(list, rows)
  }, [rows, filter])

  const addToWatch = (t) => {
    const next = [...watch, t]
    setWatch(next)
    saveWatchlist(next)
  }

  return (
    <section className="panel watch">
      <div className="watch-head">
        <div>
          <h1>Скринер</h1>
          <p className="muted small">
            {UNIVERSE.length} крупных компаний по твоему чек-листу. Сверху — ближе всего к сигналу. Проверка занимает 2–4 минуты.
          </p>
        </div>
        <div className="watch-add">
          <div className="seg" role="group" aria-label="Фильтр">
            {FILTERS.map(([v, l]) => (
              <button key={v} type="button" className={filter === v ? 'on' : ''} onClick={() => setFilter(v)}>{l}</button>
            ))}
          </div>
          <button type="button" className="go" onClick={() => setRunning(true)} disabled={running}>
            {!running ? 'Запустить' : done < UNIVERSE.length ? `${done} / ${UNIVERSE.length}` : 'Готово'}
          </button>
        </div>
      </div>
      {running && (
        <div className="progress" role="progressbar" aria-valuemin="0" aria-valuemax={UNIVERSE.length} aria-valuenow={done}>
          <div style={{ width: `${(done / UNIVERSE.length) * 100}%` }} />
        </div>
      )}
      {failed > 5 && (
        <p className="warn small">
          Не загрузилось {failed} акций — похоже, Yahoo ограничил запросы. Подожди 15–20 минут и запусти снова: готовые результаты сохранятся в кэше.
        </p>
      )}
      {!running && <p className="muted" style={{ marginTop: 16 }}>Нажми «Запустить». Статус халяльности каждой акции проверяй отдельно на Zoya.</p>}
      {running && shown.length === 0 && done > 0 && <p className="muted" style={{ marginTop: 16 }}>Под этот фильтр пока ничего не подошло.</p>}
      {shown.length > 0 && (
        <TickerTable
          tickers={shown}
          rows={rows}
          onOpen={onOpen}
          action={(t) =>
            watch.includes(t) ? (
              <span className="muted small">в списке</span>
            ) : (
              <button type="button" className="x" onClick={() => addToWatch(t)} aria-label={`Добавить ${t} в наблюдение`} title="В список наблюдения">＋</button>
            )
          }
        />
      )}
    </section>
  )
}
