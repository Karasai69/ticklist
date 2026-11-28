import { useEffect, useRef, useState } from 'react'
import { analyze } from './api.js'

// Загружает анализ для списка тикеров: не больше двух запросов одновременно, чтобы не перегружать Yahoo.
export function useAnalyses(tickers, goal, capital, enabled = true) {
  const [rows, setRows] = useState({})
  const started = useRef(new Set())

  useEffect(() => {
    if (!enabled) return undefined
    let cancelled = false
    const key = (t) => `${t}|${goal}|${capital}`
    const queue = tickers.filter((t) => !started.current.has(key(t)))
    queue.forEach((t) => started.current.add(key(t)))
    const worker = async () => {
      while (queue.length && !cancelled) {
        const t = queue.shift()
        setRows((r) => ({ ...r, [t]: { loading: true } }))
        try {
          const data = await analyze(t, { goal, capital, demo: false })
          if (!cancelled) setRows((r) => ({ ...r, [t]: { data } }))
        } catch (e) {
          if (!cancelled) setRows((r) => ({ ...r, [t]: { error: e.message } }))
        }
      }
    }
    worker()
    worker()
    return () => {
      cancelled = true
      queue.forEach((t) => started.current.delete(key(t)))
    }
  }, [tickers, goal, capital, enabled])

  const forget = (t) => started.current.forEach((k) => k.startsWith(`${t}|`) && started.current.delete(k))
  return { rows, forget }
}

// чем меньше число, тем выше строка: сначала сигналы на покупку
export const ORDER = { BUY: 0, CHECK_HALAL: 1, WAIT_RR: 2, WAIT_MARKET: 3, WAIT_ENTRY: 4, WAIT_TREND: 5, NO_DATA: 6, SKIP_WEAK: 7, NOT_HALAL: 8 }

export function sortByVerdict(tickers, rows) {
  return [...tickers].sort((a, b) => {
    const da = rows[a]?.data
    const db = rows[b]?.data
    const oa = ORDER[da?.verdict.code] ?? 9
    const ob = ORDER[db?.verdict.code] ?? 9
    return oa - ob || (db?.scores.fundamental ?? 0) - (da?.scores.fundamental ?? 0) || a.localeCompare(b)
  })
}

const KEY = 'ticklist.watchlist'
export const DEFAULT_WATCHLIST = ['AAPL', 'MSFT', 'NVDA', 'GOOGL', 'AMZN']

export function loadWatchlist() {
  try {
    const v = JSON.parse(localStorage.getItem(KEY))
    if (Array.isArray(v) && v.every((x) => typeof x === 'string')) return v
  } catch {
    /* хранилище недоступно — берём список по умолчанию */
  }
  return DEFAULT_WATCHLIST
}

export function saveWatchlist(list) {
  try {
    localStorage.setItem(KEY, JSON.stringify(list))
  } catch {
    /* не страшно: список останется до перезагрузки страницы */
  }
}
