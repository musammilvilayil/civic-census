import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api.js'
import { useSession } from '../App.jsx'
import { ComplaintList, Error } from '../components.jsx'

export function useComplaints(query = '') {
  const [items, setItems] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let current = true
    const load = () => api(`/complaints${query}`)
      .then((d) => { if (current) { setItems(d); setError('') } })
      .catch((e) => current && setError(e.message))
    load()
    const timer = setInterval(load, 12000)
    return () => { current = false; clearInterval(timer) }
  }, [query])
  return { items, error }
}

export function MyReports() {
  const { user } = useSession()
  return (
    <div className="medium">
      <h1>My reports</h1>
      {user ? <Mine /> : <Nothing />}
    </div>
  )
}

const Nothing = () => (
  <div className="empty">
    <p>You have not reported anything from this browser yet. No account is needed.</p>
    <Link to="/report" className="button accent">Report an issue</Link>
  </div>
)

function Mine() {
  const { items, error } = useComplaints()
  if (items?.length === 0) return <Nothing />
  return (
    <>
      {items && <p className="muted">{items.filter((c) => !['Resolved', 'Closed', 'Rejected'].includes(c.status)).length} still open, {items.length} in all. This browser remembers them; on another device, use the tracking ID.</p>}
      <Error message={error} />
      <ComplaintList items={items} />
    </>
  )
}
