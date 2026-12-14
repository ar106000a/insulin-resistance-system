// Interactive card: drag a fasting glucose value and see where it falls.
import { useState } from 'react'
import { Scale } from './RiskVisuals'

function band(v: number) {
  if (v < 100) return { cls: 'Low', text: 'Normal fasting glucose' }
  if (v < 126) return { cls: 'Medium', text: 'Pre-diabetes range' }
  return { cls: 'High', text: 'Diabetes range' }
}

export default function GlucoseDemo({ initial = 112 }: { initial?: number }) {
  const [v, setV] = useState(initial)
  const b = band(v)
  return (
    <div className="demo-card">
      <div className="demo-head">
        <span className="demo-title">Try it: fasting glucose</span>
        <span className={`level ${b.cls}`}>{b.text}</span>
      </div>
      <div className="demo-value">{v}<small>mg/dL</small></div>
      <div className="demo-scale">
      <Scale value={v} min={60} max={180} ticks={[100, 126]} label={`Fasting glucose ${v} mg/dL, ${b.text}`}
             bands={[{ to: 100, label: 'Normal', tone: 'low' },
                     { to: 126, label: 'Pre-diabetes', tone: 'medium' },
                     { to: 180, label: 'Diabetes', tone: 'high' }]} />
      <input type="range" min={60} max={180} value={v} onChange={(e) => setV(Number(e.target.value))}
             aria-label="Fasting glucose in mg/dL, drag to change" />
      </div>
      <p className="demo-hint">Drag the marker</p>
      <p className="demo-note">
        The full check also weighs your BMI, age and family history, then gives a Low, Medium or High
        risk with the reasons behind it.
      </p>
    </div>
  )
}
