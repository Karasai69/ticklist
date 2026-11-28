import { STATUS } from '../format.js'

export default function Header({ form, setForm, onSubmit, market, loading, view, setView }) {
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  return (
    <header className="topbar">
      <form
        className="topbar-inner"
        onSubmit={(e) => {
          e.preventDefault()
          onSubmit()
        }}
      >
        <span className="logo mono">TICKLIST</span>
        <nav className="seg" aria-label="Раздел">
          <button type="button" className={view === 'analysis' ? 'on' : ''} onClick={() => setView('analysis')}>Анализ</button>
          <button type="button" className={view === 'watch' ? 'on' : ''} onClick={() => setView('watch')}>Наблюдение</button>
          <button type="button" className={view === 'screener' ? 'on' : ''} onClick={() => setView('screener')}>Скринер</button>
        </nav>
        <label className="search">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <circle cx="11" cy="11" r="7" />
            <path d="M20 20l-4-4" />
          </svg>
          <input
            value={form.ticker}
            onChange={(e) => setForm({ ...form, ticker: e.target.value.toUpperCase() })}
            aria-label="Тикер"
            placeholder="AAPL"
            maxLength={10}
            spellCheck="false"
            autoComplete="off"
          />
        </label>
        <div className="seg" role="group" aria-label="Цель">
          {[
            ['swing', 'Свинг'],
            ['long', 'Долгосрок'],
          ].map(([v, l]) => (
            <button key={v} type="button" className={form.goal === v ? 'on' : ''} onClick={() => setForm({ ...form, goal: v })}>
              {l}
            </button>
          ))}
        </div>
        <label className="capital">
          <span>Капитал, ₸</span>
          <input inputMode="numeric" value={form.capital} onChange={set('capital')} aria-label="Капитал в тенге" />
        </label>
        <label className="demo">
          <input type="checkbox" checked={form.demo} onChange={set('demo')} />
          <span>демо</span>
        </label>
        <button className="go" type="submit" disabled={loading || !form.ticker.trim()}>
          {loading ? 'Считаю…' : 'Анализ'}
        </button>
        {market?.length > 0 && (
          <div className="market mono" aria-label="Фильтр рынка">
            {market
              .filter((c) => c.id !== 'fear_greed')
              .map((c) => (
                <span key={c.id} title={c.detail || c.rule} style={{ color: STATUS[c.status].color }}>
                  {c.name} {c.status === 'pass' ? (c.name.startsWith('VIX') ? '▼' : '▲') : c.status === 'fail' ? '✕' : '–'}
                </span>
              ))}
          </div>
        )}
      </form>
    </header>
  )
}
