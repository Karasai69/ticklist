import { useState } from 'react'
import { kzt, signedPct } from '../format.js'

const MODE = { breakout: 'А · пробой', pullback: 'Б · откат', watch: 'уровни для наблюдения' }

function Field({ label, value, onChange, cls }) {
  return (
    <label className="field">
      {label}
      <input className={`mono ${cls}`} inputMode="decimal" value={value} onChange={(e) => onChange(e.target.value)} />
    </label>
  )
}

export default function TradeCalc({ plan, settings, verdict }) {
  const [v, setV] = useState({ entry: String(plan?.entry ?? ''), stop: String(plan?.stop ?? ''), target: String(plan?.target ?? '') })

  if (!plan) {
    return (
      <section className="panel calc">
        <div className="cap">Калькулятор сделки</div>
        <p className="muted small">План не строится: {verdict.title.toLowerCase()}. Сначала должны пройти бизнес и тренд.</p>
      </section>
    )
  }

  const num = (s) => parseFloat(String(s).replace(',', '.'))
  const entry = num(v.entry)
  const stop = num(v.stop)
  const target = num(v.target)
  const valid = entry > 0 && stop > 0 && target > 0 && stop < entry && target > entry
  const position = settings.capital_kzt * settings.max_position_pct
  const riskPct = valid ? (entry - stop) / entry : null
  const profitPct = valid ? (target - entry) / entry : null
  const rr = valid ? (target - entry) / (entry - stop) : null
  const shares = valid && settings.usd_kzt ? Math.floor(position / settings.usd_kzt / entry) : null
  // прибыль/риск пересчитываем вживую ниже, поэтому старое предупреждение сервера не дублируем
  const warns = (plan.warnings || []).filter((w) => !w.startsWith('Прибыль/риск'))
  if (valid && riskPct > settings.max_loss_pct) warns.push(`Риск ${(riskPct * 100).toFixed(1)}% больше лимита ${settings.max_loss_pct * 100}%`)
  if (valid && rr < 2) warns.push(`Прибыль/риск ${rr.toFixed(1)} : 1 — меньше 2 : 1`)
  if (!valid) warns.push('Нужно: стоп < вход < цель')

  return (
    <section className="panel calc">
      <div className="cap">Калькулятор сделки · {MODE[plan.mode]}</div>
      <div className="fields">
        <Field label="Вход" value={v.entry} onChange={(x) => setV({ ...v, entry: x })} cls="c-blue" />
        <Field label="Стоп" value={v.stop} onChange={(x) => setV({ ...v, stop: x })} cls="c-red" />
        <Field label="Цель" value={v.target} onChange={(x) => setV({ ...v, target: x })} cls="c-green" />
      </div>
      <dl className="kv mono">
        <dt>Позиция ({Math.round(settings.max_position_pct * 100)}%)</dt>
        <dd>{kzt(position)}{shares != null ? ` · ${shares} шт.` : ''}</dd>
        <dt>Риск {valid ? signedPct(-riskPct) : ''}</dt>
        <dd className="c-red">{valid ? `−${kzt(position * riskPct)}` : '—'}</dd>
        <dt>Прибыль {valid ? signedPct(profitPct) : ''}</dt>
        <dd className="c-green">{valid ? `+${kzt(position * profitPct)}` : '—'}</dd>
        <dt className="sep">Прибыль / риск</dt>
        <dd className="sep">{valid ? `${rr.toFixed(1)} : 1` : '—'}</dd>
      </dl>
      {warns.map((w) => (
        <p key={w} className="warn small">! {w}</p>
      ))}
      {plan.mode === 'watch' && <p className="muted small">Сигнала ещё нет — это уровни, на которых он может появиться.</p>}
    </section>
  )
}
