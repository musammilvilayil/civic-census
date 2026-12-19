import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from '../api.js'
import { useSession } from '../App.jsx'
import { Error, Map } from '../components.jsx'

function useRows(path) {
  const [rows, setRows] = useState([])
  const [error, setError] = useState('')
  const load = useCallback(() => api(path).then(setRows).catch((e) => setError(e.message)), [path])
  useEffect(() => { load() }, [load])
  const run = async (url, body) => {
    setError('')
    try {
      await api(url, { method: 'POST', body })
      await load()
      return true
    } catch (e) {
      setError(e.message)
      return false
    }
  }
  return { rows, error, run }
}

export function Users() {
  const { user, meta } = useSession()
  const { rows, error, run } = useRows('/users')
  const areas = useMemo(() => rows.filter((u) => u.role === 'authority')
    .map((u) => ({ ...u, km: meta.radius_km, waiting: !u.approved })), [rows, meta.radius_km])
  return (
    <div className="wide">
      <h1>People</h1>
      <p className="muted">An authority is in charge of the {meta.radius_km} km around their location, once you approve them. Amber circles are not approved.</p>
      <Error message={error} />
      {areas.length > 0 && <Map fit centre={[areas[0].latitude, areas[0].longitude]} areas={areas} height={340} />}
      <div className="table card">
        <table>
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Location</th><th>Account</th></tr></thead>
          <tbody>
            {rows.map((u) => (
              <tr key={u.id}>
                <td>{u.name}{!u.approved && <span className="chip p-medium waiting">Waiting</span>}</td><td>{u.email}</td><td className="cap">{u.role}</td><td>{u.latitude == null ? '–' : `${u.latitude.toFixed(4)}, ${u.longitude.toFixed(4)}`}</td>
                <td>
                  {u.id === user.id ? 'You' : (
                    <button className={`button small ${u.approved ? 'ghost' : 'accent'}`} onClick={() => run(`/users/${u.id}`, { approved: !u.approved })}>
                      {u.approved ? 'Disable' : 'Approve'}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export function Categories() {
  const { meta, loadMeta } = useSession()
  const { rows, error, run } = useRows('/categories')
  const [form, setForm] = useState({ name: '', department_id: meta.departments[0].id, base_severity: 45 })

  const add = async (e) => {
    e.preventDefault()
    if (await run('/categories', form)) {
      setForm({ ...form, name: '' })
      loadMeta()
    }
  }

  return (
    <div className="wide">
      <h1>Categories</h1>
      <form className="filters" onSubmit={add}>
        <label className="grow">New category<input required minLength={3} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
        <label>Department
          <select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: Number(e.target.value) })}>
            {meta.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
        <label>Base severity (0–100)<input type="number" min={0} max={100} value={form.base_severity} onChange={(e) => setForm({ ...form, base_severity: Number(e.target.value) })} /></label>
        <button className="button">Add</button>
      </form>
      <Error message={error} />
      <div className="table card">
        <table>
          <thead><tr><th>Category</th><th>Department</th><th>Base severity</th><th>Shown to citizens</th></tr></thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id}>
                <td>{c.name}</td><td>{c.department}</td><td>{c.base_severity}</td>
                <td><button className="button ghost small" onClick={async () => { if (await run(`/categories/${c.id}/toggle`)) loadMeta() }}>{c.active ? 'Hide' : 'Show'}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
