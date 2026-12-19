import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { api, home, when, words } from '../api.js'
import { useSession } from '../App.jsx'
import { Arrow, Error, Map, Photo, Priority, Progress, Skeleton, Star, Status } from '../components.jsx'

const FINISHED = ['Resolved', 'Closed', 'Rejected']
const BACK = { citizen: 'My reports', authority: 'Dashboard', admin: 'Dashboard' }
const SAID = {
  start: 'Work started. The person who reported it has been told.',
  decline: 'Passed to the next nearest authority.',
  resolve: 'Marked resolved. The person who reported it can now rate it.',
  assign: 'Authority assigned and notified.',
  review: 'Category confirmed and sent to the nearest authority.',
  status: 'Status updated.',
  feedback: 'Thank you for the rating.',
  expire: 'Deadline passed: escalated.',
}

/** A person settles what the AI and the reporter did not agree on. */
function Review({ c, run }) {
  const { meta } = useSession()
  const [categoryId, setCategoryId] = useState(c.category_id)
  return (
    <div className="review">
      <p>{c.review_reason}</p>
      <label>Correct category
        <select value={categoryId} onChange={(e) => setCategoryId(Number(e.target.value))}>
          {meta.categories.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
        </select>
      </label>
      <button className="button accent" onClick={() => run(`/complaints/${c.id}/review`, { category_id: categoryId })}>Confirm and assign</button>
    </div>
  )
}

function StatusButtons({ c, run, options }) {
  const [remarks, setRemarks] = useState('')
  return (
    <>
      <label>Remarks<input maxLength={300} value={remarks} onChange={(e) => setRemarks(e.target.value)} placeholder="Shown in the history; required to reject" /></label>
      <div className="button-row">
        {options.filter(([s]) => s !== c.status).map(([s, label]) => (
          <button key={s} className="button ghost small" onClick={() => run(`/complaints/${c.id}/status`, { status: s, remarks })}>{label}</button>
        ))}
      </div>
    </>
  )
}

function AuthorityActions({ c, run }) {
  const { user } = useSession()
  const [proof, setProof] = useState(null)
  const [work, setWork] = useState('')
  if (c.duplicate_of) return null
  const mine = c.assigned_to === user.id
  const waiting = ['Submitted', 'Assigned'].includes(c.status)

  const resolve = () => {
    const body = new FormData()
    body.append('photo', proof)
    body.append('remarks', work)
    run(`/complaints/${c.id}/resolve`, body)
  }

  const options = FINISHED.includes(c.status)
    ? [['In Progress', 'Reopen'], ...(c.status === 'Resolved' ? [['Closed', 'Mark closed']] : [])]
    : [['Rejected', 'Reject']]

  return (
    <section className="card pad actions form">
      <h2>{mine ? 'Your task' : 'In your area'}</h2>
      {!mine && c.authority && !FINISHED.includes(c.status) && <p className="muted">{c.authority} has this one. You can still take it over.</p>}
      {!FINISHED.includes(c.status) && <a className="button ghost" target="_blank" rel="noreferrer" href={`https://www.google.com/maps/dir/?api=1&destination=${c.latitude},${c.longitude}`}>Navigate there</a>}
      {c.status === 'Under Review' && <Review c={c} run={run} />}
      {waiting && <button className="button" onClick={() => run(`/complaints/${c.id}/start`, {})}>Start work</button>}
      {mine && c.status === 'Assigned' && <button className="button ghost" onClick={() => run(`/complaints/${c.id}/decline`, {})}>I am busy, pass it on</button>}
      {c.status === 'In Progress' && (
        <>
          <label>After photo (proof)<input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setProof(e.target.files[0] || null)} /></label>
          <label>What did you do?<input maxLength={300} value={work} onChange={(e) => setWork(e.target.value)} /></label>
          <button className="button accent" disabled={!proof} onClick={resolve}>Mark resolved</button>
        </>
      )}
      <StatusButtons c={c} run={run} options={options} />
    </section>
  )
}

function AdminActions({ c, run }) {
  const { meta } = useSession()
  const [people, setPeople] = useState([])
  const [authorityId, setAuthorityId] = useState('')

  useEffect(() => {
    api(`/authorities?complaint_id=${c.id}`).then(setPeople).catch(() => {})
  }, [c.id, c.assigned_to])

  if (c.duplicate_of) return null

  return (
    <section className="card pad actions form">
      <h2>Manage</h2>
      {c.status === 'Under Review' && <Review c={c} run={run} />}
      {!FINISHED.includes(c.status) && (
        <>
          <label>Authority
            <select value={authorityId} onChange={(e) => setAuthorityId(e.target.value)}>
              <option value="">The nearest one</option>
              {people.map((p) => <option key={p.id} value={p.id}>{p.name} · {p.km} km away · {p.open_tasks} open</option>)}
            </select>
          </label>
          <button className="button" onClick={() => run(`/complaints/${c.id}/assign`, { authority_id: Number(authorityId) || null })}>{c.assigned_to ? 'Reassign' : 'Assign'}</button>
        </>
      )}
      <StatusButtons c={c} run={run} options={[['In Progress', 'Mark in progress'], ['Resolved', 'Mark resolved'], ['Closed', 'Mark closed'], ['Rejected', 'Reject']]} />
      {meta.demo && !FINISHED.includes(c.status) && (
        <button className="button ghost small" onClick={() => run(`/complaints/${c.id}/expire`, {})}>Demo: miss the deadline now</button>
      )}
    </section>
  )
}

function Rating({ c, run }) {
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState('')
  if (c.feedback) {
    return <section className="card pad"><h2>Your rating</h2><p className="stars" role="img" aria-label={`${c.feedback.rating} of 5 stars`}>{[1, 2, 3, 4, 5].map((n) => <span key={n} className={n <= c.feedback.rating ? 'on' : ''}><Star /></span>)}</p><p>{c.feedback.comment}</p></section>
  }
  if (!['Resolved', 'Closed'].includes(c.status)) return null
  return (
    <section className="card pad form">
      <h2>Was it fixed well?</h2>
      <div className="stars" role="radiogroup" aria-label="Rating">
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} type="button" role="radio" aria-checked={rating === n} aria-label={`${n} stars`} className={n <= rating ? 'on' : ''} onClick={() => setRating(n)}><Star /></button>
        ))}
      </div>
      <label>Comment<input maxLength={300} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
      <button className="button" disabled={!rating} onClick={() => run(`/complaints/${c.id}/feedback`, { rating, comment })}>Send rating</button>
    </section>
  )
}

export default function Detail() {
  const { id } = useParams()
  const { user } = useSession()
  const { state } = useLocation()
  const [c, setC] = useState(null)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(''), 4000)
    return () => clearTimeout(timer)
  }, [toast])

  const load = useCallback(() => api(`/complaints/${id}`).then(setC).catch((e) => setError(e.message)), [id])

  useEffect(() => {
    setC(null)
    setError('')
    load()
    const timer = setInterval(load, 10000)
    return () => clearInterval(timer)
  }, [load])

  const run = async (path, body) => {
    if (busy) return false
    setError('')
    setToast('')
    setBusy(true)
    try {
      await api(path, { method: 'POST', body })
      await load()
      setToast(SAID[path.split('/').at(-1)] || '')
      return true
    } catch (e) {
      setError(e.message)
      return false
    } finally {
      setBusy(false)
    }
  }

  if (!c) return <div className="medium">{error ? <Error message={error} /> : <Skeleton rows={3} />}</div>
  const f = c.factors

  return (
    <div className={`detail ${busy ? 'busy' : ''}`} aria-busy={busy}>
      <div className="detail-head">
        <Link to={state?.from || home[user.role]} className="back"><Arrow back /> {BACK[user.role]}</Link>
        {state?.created && <p className="success" role="status">Sent. Your tracking ID is <b>{c.tracking_id}</b>. Keep it to follow this from any phone or computer.</p>}
        <h1>{c.category}</h1>
        <p className="muted">{c.tracking_id} · {when(c.created_at)} · {c.department}</p>
        <div className="row-tags">
          <Priority value={c.priority} score={c.priority_score} />
          <Status value={c.status} />
          {c.escalated && <span className="chip p-high">Escalated</span>}
          {c.report_count > 1 && <span className="chip">{c.report_count} reports</span>}
        </div>
        {c.duplicate_of && <p className="ai-note">Someone had already reported this as <b>{c.duplicate_of}</b>. You will get the same updates.</p>}
        <Progress status={c.status} history={c.history} />
      </div>

      <div className="detail-main">
        {c.image && <><h2>Reported photo</h2><Photo src={c.image} boxes={c.boxes} issue={c.category_key} alt={`Reported ${c.category}`} /></>}
        {c.proof_image && <><h2>After the repair</h2><Photo src={c.proof_image} alt="Proof of repair" /></>}
        <dl className="facts card pad">
          <dt>Description</dt><dd>{c.description || 'None'}</dd>
          <dt>Location</dt><dd>{c.address || `${c.latitude.toFixed(5)}, ${c.longitude.toFixed(5)}`}</dd>
          <dt>Zone</dt><dd>{c.zone}</dd>
          <dt>In charge</dt><dd>{c.authority || 'Waiting for an authority'}</dd>
          <dt>Fix by</dt><dd>{FINISHED.includes(c.status) ? 'Finished' : when(c.due_at) || 'Set on assignment'}</dd>
        </dl>
        <Map centre={[c.latitude, c.longitude]} value={[c.latitude, c.longitude]} height={260} />
      </div>

      <aside className="detail-side">
        <Error message={error} />
        {user.role === 'authority' && <AuthorityActions key={c.id} c={c} run={run} />}
        {user.role === 'admin' && <AdminActions key={c.id} c={c} run={run} />}
        {user.role === 'citizen' && c.mine && <Rating c={c} run={run} />}

        <section className="card pad">
          <h2>Why this priority</h2>
          {[['Severity', f.severity, 'weight 40%'], ['Location risk', f.location, 'weight 25%'], ['Repeat reports', f.reports, 'weight 20%'], ['AI confidence', f.confidence, 'weight 15%']].map(([name, value, weight]) => (
            <div className="meter" key={name}>
              <span>{name} <small className="muted">{weight}</small></span><b>{value ?? 0}</b>
              <i><u style={{ width: `${value ?? 0}%` }} /></i>
            </div>
          ))}
          {f.near?.length > 0 && <p className="muted">Nearby: {f.near.join(', ')}</p>}
          <p className="muted">{c.image ? `AI saw: ${c.detected_issue ? `${words(c.detected_issue)} (${Math.round(c.confidence * 100)}%)` : 'nothing it recognises'}.` : 'No photo for the AI to check.'} The authority has the final say.</p>
        </section>

        <section className="card pad">
          <h2>History</h2>
          <ul className="timeline">
            {c.history.map((h, i) => <li key={i}><b>{h.status}</b><span>{h.remarks}</span><small>{when(h.at)} · {h.by}</small></li>)}
          </ul>
        </section>
      </aside>
      <div className="toast-slot" role="status">{toast && <p className="toast">{toast}</p>}</div>
    </div>
  )
}
