import { useEffect, useState } from 'react'
import { api, hours } from '../api.js'
import { useSession } from '../App.jsx'
import { Error, Skeleton } from '../components.jsx'

function Bars({ title, data }) {
  const max = Math.max(1, ...data.map(([, n]) => n))
  return (
    <section className="card pad">
      <h2>{title}</h2>
      {data.length === 0 && <p className="muted">No reports yet.</p>}
      {data.map(([name, count]) => (
        <div className="meter" key={name}><span>{name}</span><b>{count}</b><i><u style={{ width: `${(count / max) * 100}%` }} /></i></div>
      ))}
    </section>
  )
}

export default function Statistics() {
  const { user, meta } = useSession()
  const [stats, setStats] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api('/stats').then(setStats).catch((e) => setError(e.message))
  }, [])

  const max = Math.max(1, ...(stats?.daily.map((d) => d.count) || []))

  return (
    <div className="medium">
      <h1>Statistics</h1>
      <p className="muted">{user.role === 'admin' ? 'All areas together.' : `Reports within ${meta.radius_km} km of you.`}</p>
      <Error message={error} />
      {!stats && !error && <Skeleton />}
      {stats && (
        <>
          <dl className="stats">
            {[['Open now', stats.open], ['Missed the deadline', stats.escalated], ['Fixed', stats.resolved],
              ['Average time to fix', stats.average_hours == null ? '–' : hours(stats.average_hours)],
              ['Rating out of 5', stats.rating ?? '–'], ['Repeat reports joined', stats.duplicates]].map(([name, value]) => (
              <div key={name}><dt>{name}</dt><dd>{value}</dd></div>
            ))}
          </dl>
          <div className="charts">
            <section className="card pad">
              <h2>New reports, last 14 days</h2>
              <div className="columns" role="img" aria-label={stats.daily.map((d) => `${d.date}: ${d.count}`).join(', ')}>
                {stats.daily.map((d) => (
                  <span key={d.date} title={`${d.date}: ${d.count}`}><i style={{ height: `${(d.count / max) * 100}%` }} /><small>{Number(d.date.slice(8))}</small></span>
                ))}
              </div>
            </section>
            <Bars title="By type of problem" data={stats.by_category} />
            <Bars title="By place" data={stats.by_zone} />
          </div>
        </>
      )}
    </div>
  )
}
