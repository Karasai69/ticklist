import { useMemo, useRef, useState } from 'react'
import { PHASES, usd } from '../format.js'

const W = 900          // ширина viewBox
const PLOT_W = 836     // область свечей, справа — метки цен
const PRICE_H = 290    // высота ценовой области
const VOL_TOP = 300
const VOL_H = 60
const H = VOL_TOP + VOL_H + 22   // + подписи дат

function polyline(values, x, y) {
  // SMA бывает null в начале — рисуем только непрерывные куски
  const parts = []
  let cur = []
  values.forEach((v, i) => {
    if (v == null) {
      if (cur.length) parts.push(cur)
      cur = []
    } else cur.push(`${x(i).toFixed(1)},${y(v).toFixed(1)}`)
  })
  if (cur.length) parts.push(cur)
  return parts.map((p) => p.join(' '))
}

export default function PriceChart({ data }) {
  const { chart, levels, plan } = data
  const candles = chart.candles
  const svgRef = useRef(null)
  const [hover, setHover] = useState(null)

  const g = useMemo(() => {
    const n = candles.length
    const step = PLOT_W / n
    const lineLevels = [plan?.entry, plan?.stop, plan?.target, levels.base_top, levels.base_bottom].filter(
      (v) => v != null,
    )
    let lo = Math.min(...candles.map((c) => c.l))
    let hi = Math.max(...candles.map((c) => c.h))
    // уровни плана добавляем в масштаб, только если они не слишком далеко от цены
    lineLevels.forEach((v) => {
      if (v > lo * 0.85 && v < hi * 1.15) {
        lo = Math.min(lo, v)
        hi = Math.max(hi, v)
      }
    })
    const pad = (hi - lo) * 0.06
    lo -= pad
    hi += pad
    const x = (i) => i * step + step / 2
    const y = (p) => 8 + (1 - (p - lo) / (hi - lo)) * (PRICE_H - 8)
    const vmax = Math.max(...candles.map((c) => c.v)) || 1
    const vy = (v) => VOL_TOP + VOL_H - (v / vmax) * VOL_H
    const bw = Math.max(1, step * 0.62)

    let up = '', dn = '', upW = '', dnW = '', vUp = '', vDn = ''
    candles.forEach((c, i) => {
      const cx = x(i)
      const top = y(Math.max(c.o, c.c))
      const bot = y(Math.min(c.o, c.c))
      const body = `M${(cx - bw / 2).toFixed(1)} ${top.toFixed(1)}h${bw.toFixed(1)}v${Math.max(bot - top, 0.8).toFixed(1)}h${(-bw).toFixed(1)}z`
      const wick = `M${cx.toFixed(1)} ${y(c.h).toFixed(1)}V${y(c.l).toFixed(1)}`
      const vol = `M${(cx - bw / 2).toFixed(1)} ${VOL_TOP + VOL_H}h${bw.toFixed(1)}V${vy(c.v).toFixed(1)}h${(-bw).toFixed(1)}z`
      if (c.c >= c.o) {
        up += body
        upW += wick
        vUp += vol
      } else {
        dn += body
        dnW += wick
        vDn += vol
      }
    })

    const idx = (date) => {
      if (!date) return -1
      const i = candles.findIndex((c) => c.t >= date)
      return i === -1 ? n - 1 : i
    }
    const base =
      levels.base_top != null
        ? { x0: x(Math.max(idx(levels.base_start), 0)) - step / 2, x1: x(idx(levels.base_end)) + step / 2 }
        : null

    const grid = [0.2, 0.4, 0.6, 0.8].map((f) => lo + (hi - lo) * (1 - f))
    const months = []
    let lastM = ''
    candles.forEach((c, i) => {
      const m = c.t.slice(0, 7)
      if (m !== lastM) {
        if (lastM && i > 4 && i < n - 4) months.push({ i, label: new Date(c.t).toLocaleDateString('ru-RU', { month: 'short' }) })
        lastM = m
      }
    })
    return { n, step, x, y, up, dn, upW, dnW, vUp, vDn, base, grid, months, lo, hi }
  }, [candles, levels, plan])

  const last = candles[candles.length - 1]
  const inRange = (v) => v != null && v >= g.lo && v <= g.hi
  const tags = [
    plan && { v: plan.target, cls: 'tag-green', name: 'цель' },
    { v: last.c, cls: 'tag-white', name: 'цена' },
    // при пробое вход = текущая цена — вторую метку с той же ценой не рисуем
    plan && Math.abs(plan.entry - last.c) / last.c > 0.003 && { v: plan.entry, cls: 'tag-blue', name: 'вход' },
    plan && { v: plan.stop, cls: 'tag-red', name: 'стоп' },
  ].filter((t) => t && inRange(t.v))

  // разводим метки, чтобы не налезали друг на друга
  const placed = []
  tags
    .map((t) => ({ ...t, ty: g.y(t.v) }))
    .sort((a, b) => a.ty - b.ty)
    .forEach((t) => {
      const prev = placed[placed.length - 1]
      placed.push({ ...t, ty: prev && t.ty - prev.ty < 20 ? prev.ty + 20 : t.ty })
    })

  const onMove = (e) => {
    const r = svgRef.current.getBoundingClientRect()
    const vx = ((e.clientX - r.left) / r.width) * W
    const i = Math.floor(vx / g.step)
    setHover(i >= 0 && i < g.n ? i : null)
  }
  const hc = hover != null ? candles[hover] : null
  const s50 = chart.sma50[chart.sma50.length - 1]
  const s200 = chart.sma200[chart.sma200.length - 1]

  // полоса фаз под графиком
  const phaseName = levels.phase ? `Фаза ${levels.phase} · ${PHASES[levels.phase]}` : 'Фаза не определена'
  const baseL = g.base ? (g.base.x0 / W) * 100 : null
  const baseR = g.base ? 100 - (g.base.x1 / W) * 100 : null

  return (
    <section className="panel chart-panel">
      <div className="chart-head">
        <span className="ticker">{data.ticker}</span>
        <span className="muted">{data.name}</span>
        <span className="price mono">{usd(data.price)}</span>
      </div>
      <div className="legend mono">
        <span><b style={{ color: 'var(--amber)' }}>━</b> SMA 50 {usd(s50)}</span>
        <span><b style={{ color: 'var(--purple)' }}>━</b> SMA 200 {usd(s200)}</span>
        {plan && <span><b style={{ color: 'var(--blue)' }}>━</b> вход {usd(plan.entry)}</span>}
        {plan && <span><b style={{ color: 'var(--red)' }}>┅</b> стоп {usd(plan.stop)}</span>}
        {plan && <span><b style={{ color: 'var(--green)' }}>┅</b> цель {usd(plan.target)}</span>}
        <span className="legend-right">
          {hc
            ? `${new Date(hc.t).toLocaleDateString('ru-RU')} · O ${usd(hc.o)} H ${usd(hc.h)} L ${usd(hc.l)} C ${usd(hc.c)}`
            : `Дневной · ${g.n} дней${data.demo ? ' · демо' : ''}`}
        </span>
      </div>

      <svg
        ref={svgRef}
        viewBox={`0 0 ${W} ${H}`}
        className="chart"
        role="img"
        aria-label={`Свечной график ${data.ticker} за ${g.n} дней`}
        onMouseMove={onMove}
        onMouseLeave={() => setHover(null)}
      >
        {g.grid.map((p) => (
          <g key={p}>
            <line x1="0" x2={PLOT_W} y1={g.y(p)} y2={g.y(p)} className="grid" />
            {/* подпись оси прячем, если рядом цветная метка цены */}
            {!placed.some((t) => Math.abs(t.ty - g.y(p)) < 16) && (
              <text x={PLOT_W + 6} y={g.y(p) + 4} className="axis">{usd(p, p >= 1000 ? 0 : 2)}</text>
            )}
          </g>
        ))}
        {g.base && (
          <g>
            <rect
              x={g.base.x0}
              y={g.y(levels.base_top)}
              width={Math.max(g.base.x1 - g.base.x0, 2)}
              height={g.y(levels.base_bottom) - g.y(levels.base_top)}
              className="base-box"
            />
            <text
              x={g.base.x0 + 4}
              y={g.y(levels.base_top) > 22 ? g.y(levels.base_top) - 6 : g.y(levels.base_bottom) + 14}
              className="base-label"
            >
              БАЗА
            </text>
          </g>
        )}
        <path d={g.vUp} className="vol-up" />
        <path d={g.vDn} className="vol-dn" />
        {polyline(chart.sma200, g.x, g.y).map((pts, i) => (
          <polyline key={`s200-${i}`} points={pts} className="sma200" />
        ))}
        {polyline(chart.sma50, g.x, g.y).map((pts, i) => (
          <polyline key={`s50-${i}`} points={pts} className="sma50" />
        ))}
        <path d={g.upW} className="wick-up" />
        <path d={g.dnW} className="wick-dn" />
        <path d={g.up} className="body-up" />
        <path d={g.dn} className="body-dn" />

        {plan && inRange(plan.target) && <line x1="0" x2={PLOT_W} y1={g.y(plan.target)} y2={g.y(plan.target)} className="lvl-target" />}
        {plan && inRange(plan.entry) && <line x1="0" x2={PLOT_W} y1={g.y(plan.entry)} y2={g.y(plan.entry)} className="lvl-entry" />}
        {plan && inRange(plan.stop) && <line x1="0" x2={PLOT_W} y1={g.y(plan.stop)} y2={g.y(plan.stop)} className="lvl-stop" />}

        {hc && (
          <g>
            <line x1={g.x(hover)} x2={g.x(hover)} y1="0" y2={VOL_TOP + VOL_H} className="crosshair" />
            <line x1="0" x2={PLOT_W} y1={g.y(hc.c)} y2={g.y(hc.c)} className="crosshair" />
          </g>
        )}

        {placed.map((t) => (
          <g key={t.name}>
            <rect x={PLOT_W + 2} y={t.ty - 10} width={W - PLOT_W - 2} height="20" rx="3" className={t.cls} />
            <text x={PLOT_W + 7} y={t.ty + 4} className="tag-text">{usd(t.v, t.v >= 1000 ? 0 : 2)}</text>
          </g>
        ))}

        {g.months.map((m) => (
          <text key={m.i} x={g.x(m.i)} y={H - 6} className="axis" textAnchor="middle">{m.label}</text>
        ))}
      </svg>

      <div className="phase-strip">
        {g.base ? (
          <>
            <div className="phase-seg" style={{ left: 0, width: `${baseL}%` }} data-phase={levels.phase}>
              {phaseName}
            </div>
            <div className="phase-seg base" style={{ left: `${baseL}%`, right: `${Math.max(baseR, 0)}%` }}>
              База {usd(levels.base_bottom)}–{usd(levels.base_top)}
            </div>
          </>
        ) : (
          <div className="phase-seg" style={{ left: 0, right: 0 }} data-phase={levels.phase}>
            {phaseName}
          </div>
        )}
      </div>
    </section>
  )
}
