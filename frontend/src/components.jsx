import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import L from 'leaflet'
import { when, words } from './api.js'

export const Logo = () => (
  <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
    <rect width="32" height="32" rx="9" fill="var(--ink)" />
    <path d="M16 6a8 8 0 0 0-8 8c0 6 8 12 8 12s8-6 8-12a8 8 0 0 0-8-8z" fill="var(--amber)" />
    <circle cx="16" cy="14" r="3" fill="var(--ink)" />
  </svg>
)

const ICONS = {
  pothole: 'M3 17c3 3 15 3 18 0M6 14c2 2 10 2 12 0M4 8l4-3 3 3 4-4 5 4',
  garbage: 'M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13M10 11v5M14 11v5',
  waterlogging: 'M3 12c2-2 4-2 6 0s4 2 6 0 4-2 6 0M3 18c2-2 4-2 6 0s4 2 6 0 4-2 6 0M12 3v4',
  water_leakage: 'M4 6h10a4 4 0 0 1 4 4M4 4v4M18 14c-2 3-3 4-3 5a3 3 0 0 0 6 0c0-1-1-2-3-5',
  streetlight: 'M8 21V6a3 3 0 0 1 3-3h4M13 3h6l-1 4h-4zM5 21h6M16 10v2M20 9l1 1',
  open_manhole: 'M12 6c5 0 9 2 9 4s-4 4-9 4-9-2-9-4 4-4 9-4zM3 10v4c0 2 4 4 9 4s9-2 9-4v-4M9 10h6',
  road_damage: 'M7 3L4 21M17 3l3 18M12 4v3l-2 3 3 3-2 3v4',
  infrastructure: 'M4 21V9l8-5 8 5v12M4 21h16M9 21v-6h6v6M12 8l-2 3h3l-1 3',
}

export const CategoryIcon = ({ name, size = 26 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={ICONS[name] || 'M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zM12 8v5M12 16h.01'} />
  </svg>
)

export const Arrow = ({ back }) => (
  <svg className="arrow" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={back ? 'M19 12H5M11 6l-6 6 6 6' : 'M5 12h14M13 6l6 6-6 6'} />
  </svg>
)

export const Star = () => (
  <svg width="30" height="30" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M12 2.6l2.8 5.8 6.4.9-4.6 4.5 1.1 6.3L12 17.1l-5.7 3 1.1-6.3-4.6-4.5 6.4-.9z" />
  </svg>
)

export const Skeleton = ({ rows = 4 }) => (
  <div className="skeleton" role="status" aria-label="Loading">
    {Array.from({ length: rows }, (_, i) => <i key={i} />)}
  </div>
)

export const Priority =({ value, score }) => (
  <span className={`chip p-${value.toLowerCase()}`}>{value}{score != null && ` · ${score}`}</span>
)

export const Status = ({ value }) => <span className={`chip s-${value.toLowerCase().replace(' ', '-')}`}>{value}</span>

export const Error = ({ message }) => (message ? <p className="error" role="alert">{message}</p> : null)

const STEPS = ['Submitted', 'Under Review', 'Assigned', 'In Progress', 'Resolved']

export function Progress({ status, history = [] }) {
  if (status === 'Rejected') return <p className="error">This complaint was rejected. See the history for the reason.</p>
  // "Under Review" only appears for complaints that actually needed a person to check them.
  const reviewed = status === 'Under Review' || history.some((h) => h.status === 'Under Review')
  const steps = STEPS.filter((s) => s !== 'Under Review' || reviewed)
  const index = status === 'Closed' ? steps.length - 1 : steps.indexOf(status)
  return (
    <ol className="progress" aria-label={`Status: ${status}`}>
      {steps.map((step, i) => (
        <li key={step} className={i < index ? 'done' : i === index ? 'now' : ''}>{step}</li>
      ))}
    </ol>
  )
}

export function ComplaintList({ items, empty }) {
  if (!items) return <Skeleton />
  if (!items.length) return <div className="empty">{empty}</div>
  return (
    <ul className="rows">
      {items.map((c) => (
        <li key={c.id}>
          <Link to={`/complaint/${c.id}`} className={`row edge-${c.priority.toLowerCase()}`}>
            <span className="row-icon">
              {c.image ? <img src={c.image} alt="" loading="lazy" /> : <CategoryIcon name={c.category_key} />}
            </span>
            <span className="row-main">
              <b>{c.category}</b>
              <span className="muted">{c.address || `${c.latitude.toFixed(4)}, ${c.longitude.toFixed(4)}`}</span>
              <small className="muted">{c.tracking_id} · {when(c.created_at)}{c.authority ? ` · ${c.authority}` : ''}</small>
            </span>
            <span className="row-tags">
              {c.escalated && <span className="chip p-high">Escalated</span>}
              {c.report_count > 1 && <span className="chip">{c.report_count} reports</span>}
              {c.duplicate_of && <span className="chip">Duplicate</span>}
              <Priority value={c.priority} />
              <Status value={c.status} />
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

const COLOURS = { High: '#d63b2f', Medium: '#e08a00', Low: '#18805a' }
const NONE = []

/** Leaflet map. `pins` are complaints, `areas` the circles authorities are in charge of;
 *  `value`/`onPick` turn it into a location picker, with a circle of `radius` km if given. */
export function Map({ centre, pins = NONE, areas = NONE, value, radius, onPick, height = 320, onOpen, fit }) {
  const box = useRef(null)
  const map = useRef(null)
  const layer = useRef(null)
  const pick = useRef(onPick)
  const open = useRef(onOpen)
  const fitted = useRef('')
  pick.current = onPick
  open.current = onOpen

  useEffect(() => {
    const m = L.map(box.current, { scrollWheelZoom: false }).setView(value || centre, value ? 16 : 12)
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(m)
    layer.current = L.layerGroup().addTo(m)
    m.on('click', (e) => pick.current?.([e.latlng.lat, e.latlng.lng]))
    map.current = m
    return () => m.remove()
    // The map is created once; later changes are drawn by the effect below.
  }, [])

  useEffect(() => {
    layer.current.clearLayers()
    const circle = (point, km, colour) => L.circle(point, {
      radius: km * 1000, color: colour, weight: 2, fillColor: colour, fillOpacity: 0.08, interactive: false,
    }).addTo(layer.current)
    const circles = areas.map((a) => {
      const point = [a.latitude, a.longitude]
      const colour = a.waiting ? COLOURS.Medium : '#0b3b3c'
      const name = document.createElement('span')
      name.textContent = a.name
      L.circleMarker(point, { radius: 5, color: '#fff', weight: 2, fillColor: colour, fillOpacity: 1 })
        .addTo(layer.current).bindTooltip(name)
      return circle(point, a.km, colour)
    })
    pins.forEach((p) => {
      const marker = L.circleMarker([p.latitude, p.longitude], {
        radius: 8, color: '#fff', weight: 2, fillColor: COLOURS[p.priority], fillOpacity: 1,
      }).addTo(layer.current)
      const text = document.createElement('span')
      text.textContent = `${p.category} · ${words(p.priority)} · ${p.status}`
      marker.bindTooltip(text)
      marker.on('click', () => open.current?.(p))
    })
    if (value) {
      L.circleMarker(value, { radius: 11, color: '#fff', weight: 3, fillColor: '#0b3b3c', fillOpacity: 1 }).addTo(layer.current)
      if (radius) map.current.fitBounds(circle(value, radius, '#0b3b3c').getBounds())
      else map.current.setView(value, Math.max(map.current.getZoom(), 15))
    }
    // Frame the pins, but only when the set changes, so polling does not undo the user's zoom.
    const ids = [...pins, ...areas].map((p) => p.id).join()
    if (fit && ids && ids !== fitted.current) {
      fitted.current = ids
      const all = L.latLngBounds(pins.map((p) => [p.latitude, p.longitude]))
      circles.forEach((c) => all.extend(c.getBounds()))
      map.current.fitBounds(all, { padding: [30, 30], maxZoom: 15 })
    }
  }, [pins, areas, value, radius, fit])

  return <div ref={box} className="map" style={{ height }} role="application" aria-label="Map" />
}

/** Pick a place: the browser's location, a tap on the map, or typed coordinates. */
export function LocationPicker({ centre, value, onChange, radius }) {
  const [locating, setLocating] = useState(false)
  const [error, setError] = useState('')
  const pick = (point) => { setError(''); onChange(point) }

  const locate = () => {
    setError('')
    if (!navigator.geolocation) return setError('This browser cannot share location. Tap the map instead.')
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (p) => { pick([p.coords.latitude, p.coords.longitude]); setLocating(false) },
      () => { setError('Could not get your location. Tap the map instead.'); setLocating(false) },
      { enableHighAccuracy: true, timeout: 12000 },
    )
  }

  return (
    <div>
      <button type="button" className="button ghost" onClick={locate} disabled={locating}>{locating ? 'Finding you…' : 'Use my location'}</button>
      <Map centre={centre} value={value} radius={radius} onPick={pick} height={340} />
      <div className="coords">
        <label>Latitude<input type="number" step="any" value={value?.[0] ?? ''} onChange={(e) => e.target.value && pick([Number(e.target.value), value?.[1] ?? centre[1]])} /></label>
        <label>Longitude<input type="number" step="any" value={value?.[1] ?? ''} onChange={(e) => e.target.value && pick([value?.[0] ?? centre[0], Number(e.target.value)])} /></label>
      </div>
      <Error message={error} />
    </div>
  )
}

/** Photo with the AI's boxes drawn over it. */
export function Photo({ src, boxes = [], issue, alt }) {
  const matching = boxes.filter((b) => b.issue === issue)
  // an issue can be recognised without an exact place; then there is no box to draw
  const shown = (matching.length ? matching : boxes.slice(0, 1)).filter((b) => b.box)
  return (
    <figure className="photo">
      <div>
        <img src={src} alt={alt} />
        {shown.slice(0, 4).map((b, i) => (
          <span key={i} className="box" style={{
            left: `${b.box[0] * 100}%`, top: `${b.box[1] * 100}%`,
            width: `${(b.box[2] - b.box[0]) * 100}%`, height: `${(b.box[3] - b.box[1]) * 100}%`,
          }}>
            <em>{words(b.issue)} {Math.round(b.confidence * 100)}%</em>
          </span>
        ))}
      </div>
    </figure>
  )
}
