import { useState } from 'react'
import { STATUS, pct } from '../format.js'

export default function Checklist({ title, checks, score, threshold }) {
  const [open, setOpen] = useState(null)
  const pass = score != null && threshold != null && score >= threshold
  return (
    <section className="panel list">
      <div className="list-head">
        <span>{title}</span>
        {score != null && (
          <span style={{ color: pass ? 'var(--green)' : 'var(--red)' }}>
            {pct(score)}
            {threshold != null && ` · порог ${pct(threshold)}`}
          </span>
        )}
      </div>
      {checks.map((c) => {
        const s = STATUS[c.status]
        const isOpen = open === c.id
        return (
          <div key={c.id} className={`row ${isOpen ? 'open' : ''}`}>
            <button type="button" className="row-main" onClick={() => setOpen(isOpen ? null : c.id)} aria-expanded={isOpen}>
              <span className="dot" style={{ background: s.color }} aria-label={s.label} />
              <span className="row-name">{c.name}</span>
              <span className="row-val mono" style={{ color: s.color }}>{c.value}</span>
            </button>
            {isOpen && (
              <div className="row-more">
                <div>Правило: {c.rule}</div>
                {c.detail && <div>{c.detail}</div>}
                <div style={{ color: s.color }}>
                  {s.icon} {s.label}
                </div>
              </div>
            )}
          </div>
        )
      })}
    </section>
  )
}
