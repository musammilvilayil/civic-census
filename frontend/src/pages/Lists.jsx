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
  const { items, error } = useComplaints()
  return (
    <div className="medium">
      <div className="page-head">
        <div>
          <h1>My reports</h1>
          {items?.length > 0 && <p className="muted">{items.filter((c) => !['Resolved', 'Closed', 'Rejected'].includes(c.status)).length} still open, {items.length} in all.</p>}
        </div>
      </div>
      <Error message={error} />
      <ComplaintList items={items} empty={<><p>You have not reported anything yet. Spotted something broken?</p><Link to="/report" className="button accent">Report an issue</Link></>} />
    </div>
  )
}

export function Tasks() {
  const { user, setUser } = useSession()
  const { items, error } = useComplaints()
  const open = items?.filter((c) => !['Resolved', 'Closed', 'Rejected'].includes(c.status))
  const done = items?.filter((c) => ['Resolved', 'Closed'].includes(c.status))

  const setAvailable = async (available) => {
    setUser((await api('/auth/availability', { method: 'POST', body: { available } })).user)
  }

  return (
    <div className="medium">
      <div className="page-head">
        <h1>My tasks</h1>
        <label className="switch">
          <input type="checkbox" role="switch" checked={user.available} onChange={(e) => setAvailable(e.target.checked)} />
          <span>{user.available ? 'Taking new tasks' : 'Busy: no new tasks'}</span>
        </label>
      </div>
      <Error message={error} />
      <ComplaintList items={open} empty={<p>No open tasks. New ones appear here by themselves.</p>} />
      {done?.length > 0 && (<><h2>Finished</h2><ComplaintList items={done} /></>)}
    </div>
  )
}
