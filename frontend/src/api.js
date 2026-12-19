export async function api(path, { method = 'GET', body } = {}) {
  const isForm = body instanceof FormData
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body && !isForm ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
    })
  } catch {
    throw new Error('Cannot reach the server. Is it still running?')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data?.detail
    const message = Array.isArray(detail)
      ? detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join('; ')
      : detail || `Request failed (${response.status})`
    throw Object.assign(new Error(message), { status: response.status })
  }
  return data
}

export const home = { citizen: '/my', authority: '/dashboard', admin: '/dashboard' }

export const when = (iso) =>
  iso ? new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : ''

/** "3 hours", "5 days": how long a number of hours is, in words. */
export const hours = (n) => {
  const h = Math.round(Math.abs(n))
  if (h < 1) return 'under an hour'
  return h < 48 ? `${h} hour${h === 1 ? '' : 's'}` : `${Math.round(h / 24)} days`
}

/** How far a moment is from now. */
export const span = (iso) => hours((new Date(iso) - Date.now()) / 36e5)
export const until = (iso) => (new Date(iso) < Date.now() ? `Late by ${span(iso)}` : `Due in ${span(iso)}`)

export const words = (key) => (key || '').replaceAll('_', ' ')
