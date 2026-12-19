import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { useSession } from '../App.jsx'
import { ComplaintList, Error, Map } from '../components.jsx'
import { useComplaints } from './Lists.jsx'

const NONE = []

function Bars({ title, data }) {
  const max = Math.max(1, ...data.map(([, n]) => n))
  return (
    <section className="card pad">
      <h2>{title}</h2>
      {data.map(([name, count]) => (
        <div className="meter" key={name}><span>{name}</span><b>{count}</b><i><u style={{ width: `${(count / max) * 100}%` }} /></i></div>
      ))}
    </section>
  )
}

export default function Dashboard() {
  const { user, meta } = useSession()
  const navigate = useNavigate()
  const [filter, setFilter] = useState({ status: 'open', priority: '', q: '' })
  const [stats, setStats] = useState(null)
  const query = `?${new URLSearchParams(Object.entries(filter).filter(([, v]) => v))}`
  const { items, error } = useComplaints(query)
  const area = useMemo(() => (user.role === 'authority' ? [{ ...user, km: meta.radius_km }] : NONE), [user, meta.radius_km])

  useEffect(() => {
    api('/stats').then(setStats).catch(() => {})
  }, [items])

  const set = (key) => (e) => setFilter({ ...filter, [key]: e.target.value })
  const max = Math.max(1, ...(stats?.daily.map((d) => d.count) || []))

  return (
    <div className="wide">
      <div className="page-head">
        <div>
          <h1>{user.role === 'admin' ? 'All areas' : 'Your area'}</h1>
          <p className="muted">{user.role === 'authority' && `Everything within ${meta.radius_km} km of your location. `}Most urgent first. AI: {meta.ai === 'off' ? 'off, review by hand' : `${meta.ai} model`}.</p>
        </div>
      </div>

      {stats && (
        <div className="stats">
          {[['Open', stats.open], ['High priority', stats.high_open, 'hot'], ['Escalated', stats.escalated, 'hot'], ['Needs review', stats.review],
            ['Resolved', stats.resolved], ['Duplicates merged', stats.duplicates],
            ['Avg. hours to fix', stats.average_hours ?? '–'], ['Citizen rating', stats.rating ?? '–']].map(([name, value, tone]) => (
            <div key={name} className={`stat ${tone && value > 0 ? tone : ''}`}><b>{value}</b><span>{name}</span></div>
          ))}
        </div>
      )}

      <div className="board">
        <div className="board-list">
          <div className="tabs" role="group" aria-label="Show">
            {[['open', 'Open'], ['Under Review', 'Needs review'], ['In Progress', 'In progress'], ['Resolved', 'Resolved'], ['', 'Everything']].map(([value, label]) => (
              <button key={label} type="button" aria-pressed={filter.status === value} onClick={() => setFilter({ ...filter, status: value })}>{label}</button>
            ))}
          </div>
          <div className="filters">
            <label className="grow">Search<input type="search" value={filter.q} onChange={set('q')} placeholder="Tracking ID, place or words" /></label>
            <label>Priority
              <select value={filter.priority} onChange={set('priority')}>
                <option value="">Any</option><option>High</option><option>Medium</option><option>Low</option>
              </select>
            </label>
          </div>
          <Error message={error} />
          <ComplaintList items={items} empty={<p>No complaints match these filters.</p>} />
        </div>
        <div className="board-map">
          <Map fit centre={[meta.zones[0].latitude, meta.zones[0].longitude]} pins={items || NONE} areas={area} height="100%" onOpen={(c) => navigate(`/complaint/${c.id}`)} />
          <p className="legend"><span className="l-high">High</span><span className="l-medium">Medium</span><span className="l-low">Low</span></p>
        </div>
      </div>

      {stats && (
        <div className="charts">
          <section className="card pad">
            <h2>Reports, last 14 days</h2>
            <div className="columns" role="img" aria-label={stats.daily.map((d) => `${d.date}: ${d.count}`).join(', ')}>
              {stats.daily.map((d) => (
                <span key={d.date} title={`${d.date}: ${d.count}`}><i style={{ height: `${(d.count / max) * 100}%` }} /><small>{Number(d.date.slice(8))}</small></span>
              ))}
            </div>
          </section>
          <Bars title="By category" data={stats.by_category} />
          <Bars title="By status" data={stats.by_status} />
          <Bars title="By zone" data={stats.by_zone} />
        </div>
      )}
    </div>
  )
}
