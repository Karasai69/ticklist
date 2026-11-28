export const STATUS = {
  pass: { color: 'var(--green)', label: 'прошла', icon: '✓' },
  partial: { color: 'var(--amber)', label: 'частично', icon: '!' },
  fail: { color: 'var(--red)', label: 'нет', icon: '✕' },
  na: { color: 'var(--muted)', label: 'нет данных', icon: '–' },
}

export const VERDICT_TONE = {
  BUY: 'good',
  WAIT_ENTRY: 'wait',
  WAIT_MARKET: 'wait',
  WAIT_TREND: 'wait',
  WAIT_RR: 'wait',
  CHECK_HALAL: 'wait',
  NO_DATA: 'bad',
  SKIP_WEAK: 'bad',
  NOT_HALAL: 'bad',
}

export const PHASES = { 1: 'Накопление', 2: 'Рост', 3: 'Стоит на месте', 4: 'Падение' }

export const kzt = (n) =>
  n == null || Number.isNaN(n) ? '—' : `${Math.round(n).toLocaleString('ru-RU')} ₸`

export const usd = (n, d = 2) => (n == null ? '—' : Number(n).toFixed(d))

export const pct = (x) => (x == null ? '—' : `${Math.round(x * 100)}%`)

export const signedPct = (x) => (x == null ? '—' : `${x >= 0 ? '+' : '−'}${Math.abs(x * 100).toFixed(1)}%`)
