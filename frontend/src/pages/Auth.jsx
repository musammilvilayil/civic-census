import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api, home } from '../api.js'
import { useSession } from '../App.jsx'
import CityScene from '../CityScene.jsx'
import { Error, LocationPicker } from '../components.jsx'

function useEnter() {
  const { setUser } = useSession()
  const navigate = useNavigate()
  const { state } = useLocation()
  return (user) => {
    setUser(user)
    navigate(state?.from || home[user.role])
  }
}

const DEMOS = [['authority', 'Authority', 'Handle a 10 km area'], ['admin', 'Admin', 'See everything']]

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
        <h2>Look after your area.</h2>
        <p>An authority handles every report within {meta.radius_km} km of their location. The admin sees the whole town.</p>
        <CityScene story={false} />
      </aside>
      <div className="split-main">
        <h1>Staff sign in</h1>
        <p className="muted">For authorities and the admin. <Link to="/report">Reporting an issue</Link> needs no account.</p>
        <form className="form" onSubmit={(e) => { e.preventDefault(); send('/auth/login', form) }}>
          <label>Email<input type="email" autoComplete="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
          <label>Password<input type="password" autoComplete="current-password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} /></label>
          <Error message={error} />
          <button className="button">Sign in</button>
          <p className="muted">In charge of an area? <Link to="/register">Ask to join as an authority</Link></p>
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
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [point, setPoint] = useState(null)
  const [error, setError] = useState('')
  const [sent, setSent] = useState(false)
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (!point) return setError('Set your location first. It decides which area you are in charge of.')
    try {
      await api('/auth/register', { method: 'POST', body: { ...form, latitude: point[0], longitude: point[1] } })
      setSent(true)
    } catch (err) {
      setError(err.message)
    }
  }

  if (sent) {
    return (
      <div className="narrow">
        <h1>Request sent</h1>
        <p className="card pad">The admin will check your request and location. You can sign in once it is approved.</p>
      </div>
    )
  }

  return (
    <div className="narrow">
      <h1>Join as an authority</h1>
      <p className="muted">The admin approves each request. After that, you are in charge of every report within {meta.radius_km} km of your location.</p>
      <form className="card pad form" onSubmit={submit}>
        <label>Name<input required minLength={2} maxLength={80} autoComplete="organization" value={form.name} onChange={set('name')} placeholder="Paripally Panchayat" /></label>
        <label>Email<input type="email" required autoComplete="email" value={form.email} onChange={set('email')} /></label>
        <label>Password (8 characters or more)<input type="password" required minLength={8} autoComplete="new-password" value={form.password} onChange={set('password')} /></label>
        <fieldset>
          <legend>Your location</legend>
          <LocationPicker centre={[meta.zones[0].latitude, meta.zones[0].longitude]} value={point} onChange={(p) => { setPoint(p); setError('') }} radius={meta.radius_km} />
        </fieldset>
        <Error message={error} />
        <button className="button">Send request</button>
      </form>
    </div>
  )
}
