import { useEffect, useState } from 'react'

const PINS = [[118, 92, 'high'], [236, 186, 'medium'], [398, 224, 'high'], [92, 276, 'low'], [300, 318, 'medium']]
const ROUTE = 'M92 276C120 250 150 250 170 250H355V130L318 70'

const STORY = [
  { title: 'Photo received', note: 'Pothole near a bus stop', pin: 'high' },
  { title: 'AI checked it', note: 'Pothole found, priority set', pin: 'high' },
  { title: 'Crew on the way', note: 'Assigned to a road worker', pin: 'medium' },
  { title: 'Fixed', note: 'After photo sent to the citizen', pin: 'low' },
]

/** The town illustration. One report travels from red to green, over and over. */
export default function CityScene({ story = true }) {
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const [step, setStep] = useState(still ? 3 : 0)

  useEffect(() => {
    if (!story || still) return
    const timer = setInterval(() => setStep((s) => (s + 1) % STORY.length), 2400)
    return () => clearInterval(timer)
  }, [story, still])

  const now = STORY[step]

  return (
    <div className="scene">
      <svg viewBox="0 0 480 400" role="img" aria-label="Map of a town with reported issues pinned on it">
        <rect width="480" height="400" rx="26" fill="#115052" />
        <g fill="#16595a">
          <rect x="24" y="152" width="124" height="76" rx="10" />
          <rect x="192" y="40" width="142" height="68" rx="10" />
          <rect x="376" y="152" width="80" height="76" rx="10" />
          <rect x="192" y="270" width="142" height="40" rx="10" />
        </g>
        <path d="M-10 340C90 300 150 390 260 352s150-52 240-20v90H-10z" fill="#1c7c86" />
        <g stroke="#2b6b69" strokeWidth="16" fill="none" strokeLinecap="round">
          <path d="M0 130H480M0 250H480M170 0v360M355 0v346" />
          <path d="M0 45L170 130M355 250l125 62" strokeWidth="10" />
        </g>
        <path className="route" d={ROUTE} fill="none" stroke="var(--amber)" strokeWidth="4" strokeDasharray="2 12" strokeLinecap="round" />
        {PINS.map(([x, y, level], i) => (
          <g key={i} transform={`translate(${x} ${y})`}>
            <g className="pin" style={{ animationDelay: `${i * 0.12}s` }}>
              <circle r="9" className={`f-${level}`} stroke="#fff" strokeWidth="3" />
            </g>
          </g>
        ))}
        <g transform="translate(318 70)">
          <circle className={`pulse f-${now.pin}`} r="14" />
          <circle r="14" className={`f-${now.pin} target`} stroke="#fff" strokeWidth="4" />
          {step === 3 && <path d="M-6 0l4 5 8-9" fill="none" stroke="#06382a" strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />}
        </g>
        {story && !still && (
          <g className="crew" style={{ offsetPath: `path('${ROUTE}')` }}>
            <circle r="10" fill="var(--amber)" stroke="#fff" strokeWidth="3" />
          </g>
        )}
      </svg>
      {story && (
        <div className="ticket" aria-hidden="true">
          <small>How a report moves</small>
          <b key={step}>{now.title}</b>
          <span>{now.note}</span>
          <i>{STORY.map((_, i) => <u key={i} className={i <= step ? 'on' : ''} />)}</i>
        </div>
      )}
    </div>
  )
}
