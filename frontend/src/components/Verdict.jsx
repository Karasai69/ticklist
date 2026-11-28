import { VERDICT_TONE } from '../format.js'

export default function Verdict({ verdict, summary }) {
  const tone = VERDICT_TONE[verdict.code] || 'wait'
  return (
    <section className={`panel verdict ${tone}`}>
      <div className="cap">Вердикт</div>
      <div className="verdict-title">{verdict.title}</div>
      <p>{verdict.reason}</p>
      {summary?.length > 0 && (
        <ul className="summary">
          {summary.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ul>
      )}
    </section>
  )
}
