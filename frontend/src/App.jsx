import { useCallback, useEffect, useState } from 'react'
import { analyze } from './api.js'
import Header from './components/Header.jsx'
import PriceChart from './components/PriceChart.jsx'
import Checklist from './components/Checklist.jsx'
import Verdict from './components/Verdict.jsx'
import ScoreRings from './components/ScoreRings.jsx'
import TradeCalc from './components/TradeCalc.jsx'
import FearGreed from './components/FearGreed.jsx'
import Watchlist from './components/Watchlist.jsx'
import Screener from './components/Screener.jsx'

const QUICK = ['AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMZN']

function readUrl() {
  const q = new URLSearchParams(window.location.search)
  return {
    ticker: (q.get('t') || '').toUpperCase(),
    goal: q.get('goal') === 'long' ? 'long' : 'swing',
    capital: q.get('capital') || '12000000',
    demo: q.get('demo') === '1',
  }
}

export default function App() {
  const [form, setForm] = useState(readUrl)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [view, setView] = useState(() => {
    const v = new URLSearchParams(window.location.search).get('view')
    return v === 'watch' || v === 'screener' ? v : 'analysis'
  })
  const capitalNum = Number(String(form.capital).replace(/\s/g, '').replace(',', '.')) || 12_000_000

  const run = useCallback(
    async (override) => {
      const f = { ...form, ...override }
      const ticker = f.ticker.trim().toUpperCase()
      if (!ticker) return
      const capital = Number(String(f.capital).replace(/\s/g, '').replace(',', '.')) || 12_000_000
      setForm({ ...f, ticker })
      setView('analysis')
      setLoading(true)
      setError('')
      const q = new URLSearchParams({ t: ticker, goal: f.goal, capital: String(capital) })
      if (f.demo) q.set('demo', '1')
      window.history.replaceState(null, '', `?${q}`)
      try {
        setData(await analyze(ticker, { goal: f.goal, capital, demo: f.demo }))
      } catch (e) {
        setError(e.message)
      } finally {
        setLoading(false)
      }
    },
    [form],
  )

  // тикер в адресе (?t=AAPL) — анализируем сразу при открытии
  useEffect(() => {
    if (form.ticker && view === 'analysis') run()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const s = data?.sections
  return (
    <div className="app">
      <Header form={form} setForm={setForm} onSubmit={() => run()} market={s?.market} loading={loading} view={view} setView={setView} />

      {view === 'watch' && (
        <div className="wrap" style={{ paddingTop: 16 }}>
          <Watchlist goal={form.goal} capital={capitalNum} onOpen={(t) => run({ ticker: t, demo: false })} />
        </div>
      )}

      {/* скринер не размонтируем при переходе на другую вкладку, чтобы не терять результаты */}
      <div className="wrap" style={{ paddingTop: 16, display: view === 'screener' ? 'block' : 'none' }}>
        <Screener goal={form.goal} capital={capitalNum} onOpen={(t) => run({ ticker: t, demo: false })} />
      </div>

      {view === 'analysis' && error && (
        <div className="wrap">
          <div className="panel error" role="alert">
            {error}
          </div>
        </div>
      )}

      {view === 'analysis' && !data && !loading && !error && (
        <div className="wrap">
          <section className="panel welcome">
            <h1>Чек-лист для акции по тикеру</h1>
            <p className="muted">
              20 проверок: фильтр рынка, качество бизнеса, фаза и точка входа. Итог — вердикт и план сделки.
            </p>
            <div className="quick">
              {QUICK.map((t) => (
                <button key={t} type="button" className="mono" onClick={() => run({ ticker: t })}>
                  {t}
                </button>
              ))}
              <button type="button" onClick={() => run({ ticker: 'AAPL', demo: true })}>
                Демо без интернета
              </button>
            </div>
          </section>
        </div>
      )}

      {view === 'analysis' && loading && !data && (
        <div className="wrap">
          <div className="panel loading">Считаю 20 проверок по {form.ticker}…</div>
        </div>
      )}

      {view === 'analysis' && data && (
        <main className={`wrap grid ${loading ? 'dim' : ''}`}>
          <div className="col-main">
            <PriceChart key={data.generated_at + data.ticker} data={data} />
            <div className="lists">
              <Checklist
                title="I. Бизнес"
                checks={s.fundamental}
                score={data.scores.fundamental}
                threshold={data.settings.fund_threshold}
              />
              <Checklist
                title="II. Техника"
                checks={s.technical}
                score={data.scores.technical}
                threshold={data.settings.tech_threshold}
              />
            </div>
          </div>
          <aside className="col-side">
            <Verdict verdict={data.verdict} summary={data.summary} />
            <ScoreRings scores={data.scores} settings={data.settings} market={s.market} />
            <TradeCalc key={data.generated_at + data.ticker} plan={data.plan} settings={data.settings} verdict={data.verdict} />
            <FearGreed value={data.fear_greed} />
            <Checklist title="Фильтр рынка" checks={s.market.filter((c) => c.id !== 'fear_greed')} />
          </aside>
        </main>
      )}

      <footer className="wrap foot muted small">
        {data ? `Данные: Yahoo Finance · ${new Date(data.generated_at).toLocaleString('ru-RU')} · ` : ''}
        Не инвестиционная рекомендация.
      </footer>
    </div>
  )
}
