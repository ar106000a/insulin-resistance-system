// Habits: diet, activity and sleep, attached to the latest risk check.
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import api, { errorMessage } from '../api/client'
import { Empty, ErrorNotice, Loading, NextSteps, fmtDate } from '../components/Shared'
import { RiskLabel } from '../components/RiskVisuals'
import type { HabitReport, HealthRecord } from '../types'

const DIET = [
  { v: 'healthy', t: 'Mostly home-cooked', d: 'Balanced meals, few sweets or sugary drinks' },
  { v: 'mixed', t: 'A mix', d: 'Home food most days, fast food or sweets some days' },
  { v: 'junk', t: 'Mostly fast food', d: 'Takeaway, fried food or sugary drinks most days' },
]
const ACTIVITY = [
  { v: 'high', t: 'Active', d: '150 minutes or more of exercise a week' },
  { v: 'average', t: 'Somewhat active', d: 'Walks or light activity a few times a week' },
  { v: 'low', t: 'Mostly sitting', d: 'Little exercise in a typical week' },
]
const EFFECT: Record<HabitReport['impact'], { cls: string; t: string }> = {
  positive: { cls: 'down', t: 'Helps' },
  neutral: { cls: 'flat', t: 'Neutral' },
  negative: { cls: 'up', t: 'Raises risk' },
}

function Choices({ name, legend, options, value, onChange }: {
  name: string; legend: string; value: string; onChange: (v: string) => void
  options: { v: string; t: string; d: string }[]
}) {
  return (
    <fieldset>
      <legend>{legend}</legend>
      <div className="choice-group">
        {options.map((o) => (
          <label className="choice" key={o.v}>
            <input type="radio" name={name} value={o.v} checked={value === o.v} onChange={() => onChange(o.v)} />
            <div><strong>{o.t}</strong><span>{o.d}</span></div>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export default function Lifestyle() {
  const [latest, setLatest] = useState<HealthRecord | null>(null)
  const [noRecord, setNoRecord] = useState(false)
  const [loading, setLoading] = useState(true)
  const [form, setForm] = useState({ diet_type: 'mixed', activity_level: 'average', sleep_hours: '7' })
  const [result, setResult] = useState<HealthRecord | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const { data } = await api.get<HealthRecord>('/predict/latest')
      setLatest(data)
      if (data.lifestyle) {
        setResult(data)
        setForm({
          diet_type: data.lifestyle.diet_type,
          activity_level: data.lifestyle.activity_level,
          sleep_hours: String(data.lifestyle.sleep_hours),
        })
      }
    } catch {
      setNoRecord(true)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(''); setBusy(true)
    try {
      const { data } = await api.post<{ record: HealthRecord }>('/lifestyle', {
        diet_type: form.diet_type,
        activity_level: form.activity_level,
        sleep_hours: Number(form.sleep_hours),
      })
      setResult(data.record)
      window.scrollTo({ top: 0 })
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="page"><Loading /></div>
  if (noRecord) {
    return (
      <div className="page">
        <Empty title="Check your risk first"
               action={<Link to="/assessment" className="btn">Check my risk</Link>}>
          Your habits are compared against your latest risk check, so you need one before adding them.
        </Empty>
      </div>
    )
  }

  const report = result?.lifestyle?.report

  return (
    <div className="page">
      <div className="page-head">
        <h1>Habits</h1>
        {latest && (
          <p>Linked to your check on {fmtDate(latest.created_at)}: <RiskLabel level={latest.risk_level} /> risk.</p>
        )}
      </div>

      {report && result && (
        <section className="surface">
          <div className="surface-head">
            <h2>How your habits affect your risk</h2>
            <span className="muted">Habit score <strong style={{ color: 'var(--ink)' }}>{report.lifestyle_score}</strong> of 100</span>
          </div>
          <p>{report.summary}</p>
          {report.defaults_applied && <div className="notice notice-info mt">{report.defaults_note}</div>}
          <div className="habits mt">
            {(['diet', 'activity', 'sleep'] as const).map((key) => {
              const habit = report.habits[key]
              const e = EFFECT[habit.impact]
              return (
                <div key={key}>
                  <h3>
                    {key === 'diet' ? 'Eating' : key === 'activity' ? 'Activity' : 'Sleep'}
                    <span className={`effect ${e.cls} small`}>{e.t}</span>
                  </h3>
                  <p className="muted small">{habit.note}</p>
                </div>
              )
            })}
          </div>
          <h2 className="mt" style={{ marginTop: 32 }}>What to do next</h2>
          <NextSteps items={result.recommendations} />
        </section>
      )}

      <form className="surface" style={{ maxWidth: 640 }} onSubmit={submit}>
        <h2>{report ? 'Update your habits' : 'Your typical week'}</h2>
        {error && <ErrorNotice message={error} />}
        <Choices name="diet" legend="How do you usually eat?" options={DIET} value={form.diet_type}
                 onChange={(v) => setForm({ ...form, diet_type: v })} />
        <Choices name="activity" legend="How active are you?" options={ACTIVITY} value={form.activity_level}
                 onChange={(v) => setForm({ ...form, activity_level: v })} />
        <div className="field" style={{ maxWidth: 220 }}>
          <label htmlFor="l-sleep">Sleep per night</label>
          <input id="l-sleep" type="number" inputMode="decimal" min={0} max={16} step="0.5" required
                 value={form.sleep_hours} onChange={(e) => setForm({ ...form, sleep_hours: e.target.value })} />
          <div className="hint">Hours. Seven to nine is best for blood sugar.</div>
        </div>
        <button className="btn" disabled={busy}>{busy ? 'Saving…' : report ? 'Update habits' : 'Save habits'}</button>
      </form>
    </div>
  )
}
