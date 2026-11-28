const C = 2 * Math.PI * 36

function Ring({ label, value, text, ok }) {
  const color = value == null ? 'var(--muted)' : ok ? 'var(--green)' : value >= 0.5 ? 'var(--amber)' : 'var(--red)'
  return (
    <div className="ring">
      <svg width="84" height="84" viewBox="0 0 84 84" role="img" aria-label={`${label}: ${text}`}>
        <circle cx="42" cy="42" r="36" fill="none" stroke="var(--line)" strokeWidth="7" />
        <circle
          cx="42"
          cy="42"
          r="36"
          fill="none"
          stroke={color}
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={`${(C * (value ?? 0)).toFixed(1)} ${C.toFixed(1)}`}
          transform="rotate(-90 42 42)"
        />
        <text x="42" y="47" textAnchor="middle" className="ring-text">{text}</text>
      </svg>
      <span>{label}</span>
    </div>
  )
}

export default function ScoreRings({ scores, settings, market }) {
  const m = market.filter((c) => c.id !== 'fear_greed' && c.status !== 'na')
  const mPass = m.filter((c) => c.status === 'pass').length
  return (
    <section className="panel rings">
      <Ring
        label="Бизнес"
        value={scores.fundamental}
        text={scores.fundamental == null ? '—' : `${Math.round(scores.fundamental * 100)}%`}
        ok={scores.fundamental >= settings.fund_threshold}
      />
      <Ring
        label="Техника"
        value={scores.technical}
        text={scores.technical == null ? '—' : `${Math.round(scores.technical * 100)}%`}
        ok={scores.technical >= settings.tech_threshold}
      />
      <Ring
        label="Рынок"
        value={m.length ? mPass / m.length : null}
        text={m.length ? `${mPass}/${m.length}` : '—'}
        ok={m.length > 0 && mPass === m.length}
      />
    </section>
  )
}
