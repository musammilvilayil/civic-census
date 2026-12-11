import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api, home } from '../api.js'
import { useSession } from '../App.jsx'
import CityScene from '../CityScene.jsx'
import { Error } from '../components.jsx'

function useEnter() {
  const { setUser } = useSession()
  const navigate = useNavigate()
  const { state } = useLocation()
  return (user) => {
    setUser(user)
    navigate(state?.from && user.role === 'citizen' ? state.from : home[user.role])
  }
}

const DEMOS = [['citizen', 'Citizen', 'Report and track'], ['worker', 'Field worker', 'Do the repair'],
  ['authority', 'Authority', 'Manage a department'], ['admin', 'Admin', 'See everything']]

export function Login() {
  const { meta } = useSession()
  const enter = useEnter()
  const [form, setForm] = useState({ email: '', password: '' })
  const [error, setError] = useState('')

  const send = async (path, body) => {
    setError('')
    try {
      enter((await api(path, { method: 'POST', body })).user)
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <div className="split">
      <aside className="split-art">
        <h2>One town, four jobs.</h2>
        <p>Citizens report it, officers steer it, crews fix it, and everyone sees where it stands.</p>
        <CityScene story={false} />
      </aside>
      <div className="split-main">
        <h1>Sign in</h1>
        <form className="form" onSubmit={(e) => { e.preventDefault(); send('/auth/login', form) }}>
          <label>Email<input type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
          <label>Password<input type="password" autoComplete="current-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></label>
          <Error message={error} />
          <button className="button">Sign in</button>
          <p className="muted">No account? <Link to="/register">Create one</Link></p>
        </form>
        {meta.demo && (
          <section className="demo">
            <h2>Try it without an account</h2>
            <div className="demo-grid">
              {DEMOS.map(([role, title, text]) => (
                <button key={role} onClick={() => send(`/auth/demo/${role}`)}><b>{title}</b><small>{text}</small></button>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  )
}

export function Register() {
  const { meta } = useSession()
  const enter = useEnter()
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'citizen', department_id: '', zone_id: '' })
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })
  const staff = form.role !== 'citizen'

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const body = { ...form, department_id: Number(form.department_id) || null, zone_id: Number(form.zone_id) || null }
      const data = await api('/auth/register', { method: 'POST', body })
      if (data.pending) setPending(true)
      else enter(data.user)
    } catch (err) {
      setError(err.message)
    }
  }

  if (pending) {
    return (
      <div className="narrow">
        <h1>Request sent</h1>
        <p className="card pad">An admin has to approve staff accounts. You can sign in once that is done.</p>
      </div>
    )
  }

  return (
    <div className="narrow">
      <h1>Create an account</h1>
      <form className="card pad form" onSubmit={submit}>
        <label>I am a
          <select value={form.role} onChange={set('role')}>
            <option value="citizen">Citizen</option>
            <option value="worker">Field worker (needs approval)</option>
            <option value="authority">Authority officer (needs approval)</option>
          </select>
        </label>
        <label>Full name<input required minLength={2} autoComplete="name" value={form.name} onChange={set('name')} /></label>
        <label>Email<input type="email" required autoComplete="email" value={form.email} onChange={set('email')} /></label>
        <label>Password (8 characters or more)<input type="password" required minLength={8} autoComplete="new-password" value={form.password} onChange={set('password')} /></label>
        {staff && (
          <>
            <label>Department
              <select required value={form.department_id} onChange={set('department_id')}>
                <option value="">Choose…</option>
                {meta.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </label>
            <label>Zone
              <select value={form.zone_id} onChange={set('zone_id')}>
                <option value="">Any</option>
                {meta.zones.map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
              </select>
            </label>
          </>
        )}
        <Error message={error} />
        <button className="button">Create account</button>
      </form>
    </div>
  )
}
