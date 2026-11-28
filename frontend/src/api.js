export async function analyze(ticker, { goal, capital, demo }) {
  const q = new URLSearchParams({ goal, capital: String(capital) })
  if (demo) q.set('demo', '1')
  let res
  try {
    res = await fetch(`/api/analyze/${encodeURIComponent(ticker)}?${q}`)
  } catch {
    throw new Error('Сервер не отвечает. Запусти backend: cd backend && python manage.py runserver')
  }
  let data = null
  try {
    data = await res.json()
  } catch {
    throw new Error(`Сервер вернул ошибку ${res.status}. Проверь, что Django запущен.`)
  }
  if (!res.ok) throw new Error(data?.error || `Ошибка ${res.status}`)
  return data
}
