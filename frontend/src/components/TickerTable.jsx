import { VERDICT_TONE, pct, usd } from '../format.js'

function distance(d) {
  const { levels, price } = d
  if (levels.support && price >= levels.support) return `+${((price / levels.support - 1) * 100).toFixed(1)}% над ${usd(levels.support)}`
  if (levels.support) return `ниже поддержки ${usd(levels.support)}`
  return '—'
}

// Общая таблица для «Наблюдения» и «Скринера». action(t) рисует кнопку в последней колонке.
export default function TickerTable({ tickers, rows, onOpen, action }) {
  return (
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
            <th aria-label="Действие" />
          </tr>
        </thead>
        <tbody>
          {tickers.map((t) => {
            const row = rows[t] || { loading: true }
            const d = row.data
            const halal = d?.sections.fundamental.find((c) => c.id === 'halal')
            return (
              <tr key={t}>
                <td>
                  <button type="button" className="link mono" onClick={() => onOpen(t)}>{t}</button>
                  {d && d.name !== t && <div className="muted small">{d.name}</div>}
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
                <td>{action(t)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
