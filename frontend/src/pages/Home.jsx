import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useSession } from '../App.jsx'
import CityScene from '../CityScene.jsx'
import { Arrow, CategoryIcon, Logo } from '../components.jsx'

const FLOW = [
  ['Snap it', 'Pick the issue, add a photo, drop the pin. It takes under a minute.'],
  ['AI reads it', 'YOLO checks the photo, scores how severe and urgent it is, and merges repeat reports.'],
  ['A team is sent', 'The right department’s free worker gets the task. Miss the deadline and it escalates.'],
  ['You see it fixed', 'Follow every step, see the after photo, and rate the work.'],
]

export default function Home() {
  const { meta, user } = useSession()
  const [id, setId] = useState('')
  const navigate = useNavigate()
  const canReport = !user || user.role === 'citizen'

  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <h1>See it broken.<br /><span>Get it fixed.</span></h1>
          <p>Potholes, garbage, open manholes, water leaks. Report it with a photo and watch it move from your phone to a repair crew.</p>
          {canReport && <Link to="/report" className="button accent large">Report an issue <Arrow /></Link>}
          <form className="track-box" onSubmit={(e) => { e.preventDefault(); navigate(`/track?id=${encodeURIComponent(id.trim())}`) }}>
            <label htmlFor="track-id">Already reported? Track it</label>
            <div>
              <input id="track-id" value={id} onChange={(e) => setId(e.target.value)} placeholder="CIV-2026-100100" required />
              <button className="button">Track</button>
            </div>
          </form>
        </div>
        <CityScene />
      </section>

      <section className="band">
        <h2>What needs fixing?</h2>
        <div className="picker">
          {meta.categories.map((c) => {
            const body = (
              <>
                <i><CategoryIcon name={c.key} size={30} /></i>
                <span><b>{c.name}</b><small>{c.department}</small></span>
                {canReport && <Arrow />}
              </>
            )
            return canReport
              ? <Link key={c.id} to={`/report?category=${c.id}`} className="pick">{body}</Link>
              : <div key={c.id} className="pick static">{body}</div>
          })}
        </div>
      </section>

      <section className="band tint">
        <h2>From photo to fixed</h2>
        <ol className="flow">
          {FLOW.map(([title, text]) => <li key={title}><h3>{title}</h3><p>{text}</p></li>)}
        </ol>
      </section>

      <footer className="foot">
        <div>
          <Logo />
          <p>AI-Assisted Civic Intelligence Platform</p>
        </div>
        <nav aria-label="Footer">
          {canReport && <Link to="/report">Report an issue</Link>}
          <Link to="/track">Track a request</Link>
          {!user && <Link to="/login">Sign in</Link>}
          {!user && <Link to="/register">Join as staff</Link>}
        </nav>
      </footer>
    </>
  )
}
