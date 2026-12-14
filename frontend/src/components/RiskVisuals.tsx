// Lab-report style visuals: every reading is drawn on its reference range.
import type { Factor, HealthRecord, RiskLevel } from '../types'

import { useChartColors } from '../context/ThemeContext'

type Tone = 'low' | 'medium' | 'high' | 'neutral'
interface Band { to: number; label: string; tone: Tone }

interface ScaleProps {
  value: number
  min: number
  max: number
  bands: Band[]
  ticks?: number[]          // boundary values printed under the track
  past?: number[]           // earlier readings, drawn as small rings
  label: string             // accessible description
}

const clampPct = (v: number, min: number, max: number) =>
  Math.min(100, Math.max(0, ((v - min) / (max - min)) * 100))

export function Scale({ value, min, max, bands, ticks = [], past = [], label }: ScaleProps) {
  let from = min
  return (
    <div className="scale" role="img" aria-label={label}>
      <div className="scale-track">
        {bands.map((b) => {
          const width = clampPct(Math.min(b.to, max), min, max) - clampPct(from, min, max)
          from = b.to
          return <span key={b.label} className={`tone-${b.tone}`} style={{ width: `${width}%` }} />
        })}
      </div>
      {past.map((p, i) => <span key={i} className="scale-past" style={{ left: `${clampPct(p, min, max)}%` }} />)}
      <span className="scale-marker" style={{ left: `${clampPct(value, min, max)}%` }} />
      {ticks.length > 0 && (
        <div className="scale-labels" aria-hidden>
          {ticks.map((t) => <span key={t} style={{ left: `${clampPct(t, min, max)}%` }}>{t}</span>)}
        </div>
      )}
      <div className="scale-bands">
        {(() => {
          let start = min
          return bands.map((b) => {
            const w = clampPct(Math.min(b.to, max), min, max) - clampPct(start, min, max)
            start = b.to
            return <span key={b.label} style={{ width: `${w}%` }}>{b.label}</span>
          })
        })()}
      </div>
    </div>
  )
}

const RISK_BANDS: Band[] = [
  { to: 33, label: 'Low', tone: 'low' },
  { to: 66, label: 'Medium', tone: 'medium' },
  { to: 100, label: 'High', tone: 'high' },
]

export function RiskScale({ score, past = [] }: { score: number; past?: number[] }) {
  return <Scale value={score} min={0} max={100} bands={RISK_BANDS} past={past}
                label={`Risk score ${score} out of 100`} />
}

export function Verdict({ record, note }: { record: HealthRecord; note?: string }) {
  return (
    <div>
      <div className="verdict">
        <div>
          <div className={`verdict-level ${record.risk_level}`}>{record.risk_level} risk</div>
          <div className="verdict-meta">
            Checked {new Date(record.created_at).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })}
          </div>
        </div>
        <div className="verdict-score"><b>{record.risk_percent}</b> of 100</div>
      </div>
      {note && <p className="verdict-meta">{note}</p>}
    </div>
  )
}

export function Readings({ glucose, bmi }: { glucose: number; bmi: number }) {
  const gLabel = glucose < 100 ? 'normal' : glucose < 126 ? 'pre-diabetes range' : 'diabetes range'
  const bLabel = bmi < 18.5 ? 'underweight' : bmi < 25 ? 'healthy' : bmi < 30 ? 'overweight' : 'obese'
  return (
    <div className="readings">
      <div className="reading">
        <div>
          <div className="reading-name">Fasting glucose</div>
          <div className="reading-value">{Math.round(glucose)}<small>mg/dL</small></div>
          <div className="muted small">{gLabel}</div>
        </div>
        <Scale value={glucose} min={60} max={180} ticks={[100, 126]}
               label={`Fasting glucose ${glucose} mg/dL, ${gLabel}`}
               bands={[{ to: 100, label: 'Normal', tone: 'low' },
                       { to: 126, label: 'Pre-diabetes', tone: 'medium' },
                       { to: 180, label: 'Diabetes', tone: 'high' }]} />
      </div>
      <div className="reading">
        <div>
          <div className="reading-name">Body mass index</div>
          <div className="reading-value">{bmi.toFixed(1)}</div>
          <div className="muted small">{bLabel}</div>
        </div>
        <Scale value={bmi} min={15} max={40} ticks={[18.5, 25, 30]}
               label={`BMI ${bmi.toFixed(1)}, ${bLabel}`}
               bands={[{ to: 18.5, label: 'Under', tone: 'neutral' },
                       { to: 25, label: 'Healthy', tone: 'low' },
                       { to: 30, label: 'Overweight', tone: 'medium' },
                       { to: 40, label: 'Obese', tone: 'high' }]} />
      </div>
    </div>
  )
}

export function RiskLabel({ level }: { level: RiskLevel }) {
  return <span className={`level ${level}`}>{level}</span>
}

export function ProbabilityBars({ probabilities }: { probabilities: Record<string, number> }) {
  const levels: RiskLevel[] = ['Low', 'Medium', 'High']
  const c = useChartColors()
  return (
    <div aria-label="How confident the model is in each level">
      {levels.map((lv) => {
        const p = probabilities[lv] ?? 0
        return (
          <div className="prob" key={lv}>
            <span>{lv}</span>
            <div className="prob-bar"><span style={{ width: `${p * 100}%`, background: c[lv] }} /></div>
            <span className="muted">{Math.round(p * 100)}%</span>
          </div>
        )
      })}
    </div>
  )
}

const EFFECT: Record<string, { cls: string; text: string }> = {
  'raises risk': { cls: 'up', text: 'Raises risk' },
  protective: { cls: 'down', text: 'Protective' },
  neutral: { cls: 'flat', text: 'Neutral' },
}

export function FactorList({ factors }: { factors: Factor[] }) {
  return (
    <dl className="factors">
      {factors.map((f) => {
        const e = EFFECT[f.impact] ?? { cls: 'flat', text: f.impact }
        return (
          <div key={f.factor}>
            <dt>{f.factor}</dt>
            <dd className={`effect ${e.cls}`}>{e.text}</dd>
            <dd>{f.note}</dd>
          </div>
        )
      })}
    </dl>
  )
}
