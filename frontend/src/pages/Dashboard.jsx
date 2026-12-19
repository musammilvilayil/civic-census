import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useNavigate, useNavigationType, useSearchParams } from 'react-router-dom'
import { span, until } from '../api.js'
import { useSession } from '../App.jsx'
import { Arrow, CategoryIcon, Error, Map, Skeleton, Status } from '../components.jsx'
import { useComplaints } from './Lists.jsx'

const NONE = []
const LIMIT = 500 // the server sends at most this many, open ones first
const FINISHED = ['Resolved', 'Closed', 'Rejected']
const TABS = [
  ['todo', 'To do', (c) => ['Submitted', 'Under Review', 'Assigned'].includes(c.status)],
  ['progress', 'In progress', (c) => c.status === 'In Progress'],
  ['done', 'Done', (c) => FINISHED.includes(c.status)],
  ['all', 'All', () => true],
]

/** What this person has to do next, or null when it is finished or with someone else. */
function nextStep(c, user) {
  if (FINISHED.includes(c.status)) return null
  if (c.status === 'Under Review') return 'Check the category'
  if (user.role === 'admin') return c.assigned_to ? null : 'Choose an authority'
  if (c.assigned_to && c.assigned_to !== user.id) return null
  return c.status === 'In Progress' ? 'Add the after photo' : 'Start work'
}

function timing(c) {
  if (c.status === 'Rejected') return `Reported ${span(c.created_at)} ago`
  if (FINISHED.includes(c.status)) return `Fixed ${span(c.resolved_at)} ago`
  return c.due_at ? until(c.due_at) : `Reported ${span(c.created_at)} ago`
}

function Task({ c, step, from }) {
  return (
    <li>
      <Link to={`/complaint/${c.id}`} state={{ from }} className={`row task edge-${c.priority.toLowerCase()}`}>
        <span className="row-icon">
          {c.image ? <img src={c.image} alt="" loading="lazy" /> : <CategoryIcon name={c.category_key} />}
        </span>
        <span className="row-main">
          <b>{c.category}</b>
          <span>{c.address || `${c.latitude.toFixed(4)}, ${c.longitude.toFixed(4)}`}</span>
          <small className="muted">{timing(c)}{c.report_count > 1 ? ` · reported ${c.report_count} times` : ''}</small>
        </span>
        <span className="row-tags">
          {c.priority === 'High' && !FINISHED.includes(c.status) && <span className="chip p-high">High priority</span>}
          {c.escalated && !FINISHED.includes(c.status) && <span className="chip p-medium">Missed deadline</span>}
          {FINISHED.includes(c.status) && <Status value={c.status} />}
        </span>
        {step && <span className="next">{step} <Arrow /></span>}
        {!step && !FINISHED.includes(c.status) && (
          <span className="with">{c.authority}<small>{c.status === 'In Progress' ? 'Working on it' : 'Not started yet'}</small></span>
        )}
      </Link>
    </li>
  )
}

const Tasks = ({ items, ...rest }) => (
  <ul className="rows">{items.map((c) => <Task key={c.id} c={c} step={nextStep(c, rest.user)} from={rest.from} />)}</ul>
)

function List({ tab, items, user, from, searching }) {
  if (!items.length) {
    return (
      <div className="empty">
        <p>{searching ? 'No report matches that search.' : {
          todo: 'All caught up. New reports appear here by themselves.',
          progress: 'No work is going on right now. Start a report from To do.',
          done: 'Nothing is finished yet.',
          all: 'No reports yet.',
        }[tab]}</p>
      </div>
    )
  }
  if (tab === 'done' || tab === 'all') return <Tasks items={items} user={user} from={from} />
  const yours = items.filter((c) => nextStep(c, user))
  const others = items.filter((c) => !nextStep(c, user))
  return (
    <>
      <h2>Needs you</h2>
      {yours.length ? <Tasks items={yours} user={user} from={from} /> : <p className="muted quiet">Nothing here needs you right now.</p>}
      {others.length > 0 && (
        <>
          <h2>{user.role === 'admin' ? 'With an authority' : 'With another authority nearby'}</h2>
          <Tasks items={others} user={user} from={from} />
        </>
      )}
    </>
  )
}

const read = (params) => ({
  tab: TABS.some(([key]) => key === params.get('tab')) ? params.get('tab') : 'todo',
  view: params.get('view') === 'map' ? 'map' : 'list',
  q: params.get('q') || '',
})

export default function Dashboard() {
  const { user, meta } = useSession()
  const navigate = useNavigate()
  const location = useLocation()
  // Copied to the address, so coming back from a report returns to the same place.
  const [params, setParams] = useSearchParams()
  const arrived = useNavigationType()
  const [choice, setChoice] = useState(() => read(params))
  const { tab, view, q } = choice
  const from = location.pathname + location.search
  const { items, error } = useComplaints(q.trim() ? `?q=${encodeURIComponent(q.trim())}` : '')
  const area = useMemo(() => (user.role === 'authority' ? [{ ...user, km: meta.radius_km }] : NONE), [user, meta.radius_km])
  const shown = useMemo(() => items?.filter(TABS.find(([key]) => key === tab)[2]) || NONE, [items, tab])

  // Our own changes replace the address. Anything else is a link or the back button: follow it.
  useEffect(() => {
    if (arrived !== 'REPLACE') setChoice(read(params))
  }, [params, arrived])

  const change = (changes) => {
    const next = { ...choice, ...changes }
    setChoice(next)
    setParams(Object.entries({ tab: next.tab !== 'todo' && next.tab, view: next.view === 'map' && 'map', q: next.q })
      .filter(([, v]) => v), { replace: true })
  }
  // A search looks through everything, finished reports too.
  const search = (text) => change({ q: text, ...(!text ? { tab: 'todo' } : !q ? { tab: 'all' } : {}) })
  const count = (key, test) => `${items.filter(test).length}${items.length >= LIMIT && ['done', 'all'].includes(key) ? '+' : ''}`

  return (
    <div className="medium">
      <h1>{user.role === 'admin' ? 'All areas' : 'Your area'}</h1>
      <p className="muted">
        {user.role === 'admin' ? 'Every report, most urgent first.' : `Reports within ${meta.radius_km} km of you, most urgent first.`}
        {meta.ai === 'off' && ' The AI is off, so check each photo yourself.'}
      </p>

      <div className="toolbar">
        <div className="tabs" role="group" aria-label="Show">
          {TABS.map(([key, label, test]) => (
            <button key={key} type="button" aria-pressed={tab === key} onClick={() => change({ tab: key })}>
              {label}{items && <> <b>{count(key, test)}</b></>}
            </button>
          ))}
        </div>
        <input type="search" aria-label="Search reports" placeholder="Search place or ID" maxLength={60}
          value={q} onChange={(e) => search(e.target.value)} />
        <div className="tabs" role="group" aria-label="View">
          {[['list', 'List'], ['map', 'Map']].map(([key, label]) => (
            <button key={key} type="button" aria-pressed={view === key} onClick={() => change({ view: key })}>{label}</button>
          ))}
        </div>
      </div>

      <Error message={error} />
      {!items && !error && <Skeleton />}
      {items && view === 'list' && <List tab={tab} items={shown} user={user} from={from} searching={!!q.trim()} />}
      {items && view === 'map' && (
        <>
          <Map fit centre={[meta.zones[0].latitude, meta.zones[0].longitude]} pins={shown} areas={area} height="min(56vh, 560px)"
            onOpen={(c) => navigate(`/complaint/${c.id}`, { state: { from } })} />
          <p className="legend">Tap a dot to open it. Priority: <span className="l-high">High</span><span className="l-medium">Medium</span><span className="l-low">Low</span></p>
        </>
      )}
    </div>
  )
}
