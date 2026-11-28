const label = (v) =>
  v < 25 ? 'крайний страх' : v < 45 ? 'страх' : v <= 55 ? 'нейтрально' : v <= 75 ? 'жадность' : 'крайняя жадность'

export default function FearGreed({ value }) {
  const color = value == null ? 'var(--muted)' : value < 45 ? 'var(--green)' : value <= 55 ? 'var(--text)' : 'var(--amber)'
  return (
    <section className="panel fg">
      <div className="list-head">
        <span>Страх / жадность</span>
        <span style={{ color }}>{value == null ? 'нет данных' : `${Math.round(value)} · ${label(value)}`}</span>
      </div>
      <div className="fg-bar">
        <div className="fg-fear" />
        <div className="fg-greed" />
        {value != null && <div className="fg-mark" style={{ left: `${value}%` }} />}
      </div>
      <div className="fg-legend">
        <span>страх — время покупать</span>
        <span>жадность — осторожно</span>
      </div>
    </section>
  )
}
