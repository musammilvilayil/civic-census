import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, words } from '../api.js'
import { useSession } from '../App.jsx'
import { CategoryIcon, Error, Map, Photo } from '../components.jsx'

const STEPS = ['Issue', 'Photo', 'Location', 'Details', 'Review']
const HAZARDS = {
  electric_line: 'Near an electric line or pole', water_flow: 'Water is flowing', main_road: 'On a main road',
  school: 'Near a school', hospital: 'Near a hospital',
}

export default function Report() {
  const { meta } = useSession()
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const preset = Number(params.get('category')) || null
  const [step, setStep] = useState(preset ? 1 : 0)
  const [categoryId, setCategoryId] = useState(preset)
  const [photo, setPhoto] = useState(null)
  const [preview, setPreview] = useState('')
  const [analysis, setAnalysis] = useState(null)
  const [checking, setChecking] = useState(false)
  const [point, setPoint] = useState(null)
  const [locating, setLocating] = useState(false)
  const [details, setDetails] = useState({ address: '', description: '', hazards: [] })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const category = meta.categories.find((c) => c.id === categoryId)

  useEffect(() => {
    if (!photo) return setPreview('')
    const url = URL.createObjectURL(photo)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [photo])

  useEffect(() => {
    if (!photo || !categoryId) return
    let current = true
    setAnalysis(null)
    setChecking(true)
    const body = new FormData()
    body.append('photo', photo)
    body.append('category_id', categoryId)
    api('/analyse', { method: 'POST', body })
      .then((d) => current && setAnalysis(d))
      .catch((e) => current && setError(e.message))
      .finally(() => current && setChecking(false))
    return () => { current = false }
  }, [photo, categoryId])

  const locate = () => {
    setError('')
    if (!navigator.geolocation) return setError('This browser cannot share location. Tap the map instead.')
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (p) => { setPoint([p.coords.latitude, p.coords.longitude]); setLocating(false) },
      () => { setError('Could not get your location. Tap the map instead.'); setLocating(false) },
      { enableHighAccuracy: true, timeout: 12000 },
    )
  }

  const submit = async () => {
    setBusy(true)
    setError('')
    const body = new FormData()
    body.append('category_id', categoryId)
    body.append('latitude', point[0])
    body.append('longitude', point[1])
    body.append('address', details.address)
    body.append('description', details.description)
    body.append('hazards', details.hazards.join(','))
    body.append('photo', photo)
    try {
      const created = await api('/complaints', { method: 'POST', body })
      navigate(`/complaint/${created.id}`, { state: { created: true } })
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }

  const ready = [!!categoryId, !!photo && !checking, !!point, true][step]
  const go = (n) => { setError(''); setStep(n) }
  const toggle = (h) => setDetails({ ...details, hazards: details.hazards.includes(h) ? details.hazards.filter((x) => x !== h) : [...details.hazards, h] })

  return (
    <div className="wizard">
      <h1>Report an issue</h1>
      <ol className="steps">
        {STEPS.map((s, i) => <li key={s} className={i < step ? 'done' : i === step ? 'now' : ''} aria-current={i === step ? 'step' : undefined}>{s}</li>)}
      </ol>

      <div className="card pad step-body" key={step}>
        {step === 0 && (
          <>
            <h2>What are you reporting?</h2>
            <div className="tiles compact">
              {meta.categories.map((c) => (
                <button key={c.id} type="button" className={`tile ${c.id === categoryId ? 'selected' : ''}`} aria-pressed={c.id === categoryId}
                  onClick={() => { setCategoryId(c.id); setStep(1) }}>
                  <CategoryIcon name={c.key} />
                  <b>{c.name}</b>
                </button>
              ))}
            </div>
          </>
        )}

        {step === 1 && (
          <>
            <h2>Add a photo of the {category.name.toLowerCase()}</h2>
            <label className="drop">
              <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => { setError(''); setPhoto(e.target.files[0] || null) }} />
              <span>{photo ? 'Choose a different photo' : 'Take or choose a photo'}</span>
              <small>JPG, PNG or WebP, up to 8 MB</small>
            </label>
            {preview && <Photo src={preview} boxes={analysis?.boxes} issue={category.key} alt="Your photo" />}
            {checking && <p className="ai-note scanning" role="status">AI is looking at your photo…</p>}
            {analysis && (
              <div className={`ai-note ${analysis.review_reason ? 'warn' : ''}`} role="status">
                {analysis.review_reason
                  ? <p>{analysis.review_reason} You can still send it; an officer will check.</p>
                  : analysis.detected_issue === category.key
                    ? <p>AI sees a <b>{category.name.toLowerCase()}</b> ({Math.round(analysis.confidence * 100)}% confidence).</p>
                    : <p>This category is checked by the department, not by AI.</p>}
                {analysis.suggestion && (
                  <button type="button" className="button ghost small" onClick={() => setCategoryId(analysis.suggestion.id)}>
                    Change to {analysis.suggestion.name}
                  </button>
                )}
              </div>
            )}
          </>
        )}

        {step === 2 && (
          <>
            <h2>Where is it?</h2>
            <p className="muted">Use your location, or tap the exact spot on the map.</p>
            <button type="button" className="button ghost" onClick={locate} disabled={locating}>{locating ? 'Finding you…' : 'Use my location'}</button>
            <Map centre={[meta.zones[0].latitude, meta.zones[0].longitude]} value={point} onPick={setPoint} height={340} />
            <div className="coords">
              <label>Latitude<input type="number" step="any" value={point?.[0] ?? ''} onChange={(e) => e.target.value && setPoint([Number(e.target.value), point?.[1] ?? meta.zones[0].longitude])} /></label>
              <label>Longitude<input type="number" step="any" value={point?.[1] ?? ''} onChange={(e) => e.target.value && setPoint([point?.[0] ?? meta.zones[0].latitude, Number(e.target.value)])} /></label>
            </div>
          </>
        )}

        {step === 3 && (
          <div className="form">
            <h2>Anything else?</h2>
            <label>Landmark or street<input maxLength={200} value={details.address} onChange={(e) => setDetails({ ...details, address: e.target.value })} placeholder="Near Paripally junction bus stop" /></label>
            <label>Description<textarea rows={3} maxLength={1000} value={details.description} onChange={(e) => setDetails({ ...details, description: e.target.value })} placeholder="How big is it, how long has it been there?" /></label>
            <fieldset>
              <legend>Is there extra danger?</legend>
              {Object.entries(HAZARDS).map(([key, text]) => (
                <label key={key} className="check"><input type="checkbox" checked={details.hazards.includes(key)} onChange={() => toggle(key)} /> {text}</label>
              ))}
            </fieldset>
          </div>
        )}

        {step === 4 && (
          <>
            <h2>Check and send</h2>
            <Photo src={preview} boxes={analysis?.boxes} issue={category.key} alt="Your photo" />
            <dl className="facts">
              <dt>Issue</dt><dd>{category.name}</dd>
              <dt>Goes to</dt><dd>{category.department}</dd>
              <dt>Location</dt><dd>{details.address || `${point[0].toFixed(5)}, ${point[1].toFixed(5)}`}</dd>
              <dt>Description</dt><dd>{details.description || 'None'}</dd>
              <dt>Extra danger</dt><dd>{details.hazards.map(words).join(', ') || 'None'}</dd>
            </dl>
          </>
        )}

        <Error message={error} />
        <div className="step-actions">
          {step > 0 && <button type="button" className="button ghost" onClick={() => go(step - 1)}>Back</button>}
          {step > 0 && step < 4 && <button type="button" className="button" disabled={!ready} onClick={() => go(step + 1)}>Continue</button>}
          {step === 4 && <button type="button" className="button accent" disabled={busy} onClick={submit}>{busy ? 'Sending…' : 'Send complaint'}</button>}
        </div>
      </div>
    </div>
  )
}
