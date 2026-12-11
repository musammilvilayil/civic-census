import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, when } from '../api.js'
import { Error, Priority, Progress, Skeleton } from '../components.jsx'

export default function Track() {
  const [params, setParams] = useSearchParams()
  const id = params.get('id') || ''
  const [input, setInput] = useState(id)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setData(null)
    setError('')
    if (id) api(`/track/${encodeURIComponent(id)}`).then(setData).catch((e) => setError(e.message))
  }, [id])

  return (
    <div className="medium">
      <h1>Track a request</h1>
      <form className="inline" onSubmit={(e) => { e.preventDefault(); setParams({ id: input.trim() }) }}>
        <input aria-label="Tracking ID" value={input} onChange={(e) => setInput(e.target.value)} placeholder="CIV-2026-100100" required />
        <button className="button">Track</button>
      </form>
      <Error message={error} />
      {id && !data && !error && <Skeleton rows={3} />}
      {data && (
        <section className="card pad">
          <h2>{data.tracking_id} · {data.category} <Priority value={data.priority} /></h2>
          <Progress status={data.status} history={data.history} />
          <dl className="facts">
            <dt>Reported</dt><dd>{when(data.created_at)}</dd>
            <dt>Department</dt><dd>{data.department}</dd>
            <dt>Zone</dt><dd>{data.zone}</dd>
            <dt>Reports of this issue</dt><dd>{data.report_count}</dd>
          </dl>
          <ul className="timeline">
            {data.history.map((h, i) => <li key={i}><b>{h.status}</b><small>{when(h.at)}</small></li>)}
          </ul>
        </section>
      )}
    </div>
  )
}
