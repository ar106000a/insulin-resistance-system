// Check my risk: four measurements in, a lab-report style result out.
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import api, { errorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { AlertStrip, ErrorNotice, NextSteps } from '../components/Shared'
import { ALERTS_CHANGED } from '../components/Navbar'
import { FactorList, ProbabilityBars, Readings, RiskScale, Verdict } from '../components/RiskVisuals'
import type { PredictResponse } from '../types'

export default function Assessment() {
  const { user } = useAuth()
  const [form, setForm] = useState({
    age: String(user?.age ?? ''), weight_kg: '', height_cm: '', glucose: '', family_history: false,
  })
  const [result, setResult] = useState<PredictResponse | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const set = (k: string, v: string | boolean) => setForm((f) => ({ ...f, [k]: v }))
  const w = parseFloat(form.weight_kg), h = parseFloat(form.height_cm)
  const bmi = w > 0 && h > 0 ? w / Math.pow(h / 100, 2) : null

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(''); setBusy(true)
    try {
      const { data } = await api.post<PredictResponse>('/predict', {
        age: Number(form.age), weight_kg: w, height_cm: h,
        glucose: Number(form.glucose), family_history: form.family_history,
      })
      setResult(data)
      if (data.alert) window.dispatchEvent(new Event(ALERTS_CHANGED))
      window.scrollTo({ top: 0 })
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const rec = result?.record

  if (rec && result) {
    return (
      <div className="page">
        <div className="page-head"><h1>Your result</h1></div>
        {result.alert && <AlertStrip alert={result.alert} />}

        <section className="surface">
          <Verdict record={rec} />
          <RiskScale score={rec.risk_percent} />
          <p className="mt">{rec.explanation}</p>
          {rec.used_fallback && (
            <div className="notice notice-info mt">
              The prediction model was unavailable, so this result comes from the backup rule set
              (glucose, BMI, age and family history thresholds).
            </div>
          )}
        </section>

        <div className="split">
          <section className="surface">
            <h2>Your readings</h2>
            <Readings glucose={rec.glucose} bmi={rec.bmi} />
          </section>
          <section className="surface">
            <h2>What moved your score</h2>
            <FactorList factors={rec.factors} />
            <h3 className="mt" style={{ marginBottom: 10 }}>How sure the model is</h3>
            <ProbabilityBars probabilities={rec.probabilities} />
          </section>
        </div>

        <section className="surface">
          <h2>What to do next</h2>
          <NextSteps items={rec.recommendations} />
          <div className="row mt">
            <Link to="/lifestyle" className="btn">Add my habits</Link>
            <button className="btn btn-quiet" onClick={() => setResult(null)}>Check again</button>
          </div>
        </section>

        <p className="disclaimer">{result.disclaimer}</p>
      </div>
    )
  }

  return (
    <div className="page">
      <div className="page-head">
        <h1>Check my risk</h1>
        <p>Use a fasting glucose reading from the last few weeks: from a lab report or a home glucometer,
          taken before eating.</p>
      </div>

      <form className="surface" style={{ maxWidth: 640 }} onSubmit={submit}>
        {error && <ErrorNotice message={error} />}
        <div className="fields-2">
          <div className="field">
            <label htmlFor="a-glucose">Fasting glucose</label>
            <input id="a-glucose" type="number" inputMode="decimal" required min={40} max={500} step="0.1"
                   value={form.glucose} onChange={(e) => set('glucose', e.target.value)} aria-describedby="g-hint" />
            <div className="hint" id="g-hint">mg/dL. Normal is below 100.</div>
          </div>
          <div className="field">
            <label htmlFor="a-age">Age</label>
            <input id="a-age" type="number" inputMode="numeric" required min={10} max={120}
                   value={form.age} onChange={(e) => set('age', e.target.value)} />
            <div className="hint">Years</div>
          </div>
          <div className="field">
            <label htmlFor="a-weight">Weight</label>
            <input id="a-weight" type="number" inputMode="decimal" required min={20} max={300} step="0.1"
                   value={form.weight_kg} onChange={(e) => set('weight_kg', e.target.value)} />
            <div className="hint">Kilograms</div>
          </div>
          <div className="field">
            <label htmlFor="a-height">Height</label>
            <input id="a-height" type="number" inputMode="decimal" required min={80} max={250} step="0.1"
                   value={form.height_cm} onChange={(e) => set('height_cm', e.target.value)} />
            <div className="hint">
              Centimetres{bmi !== null && bmi > 10 && bmi < 80 && <>. Your BMI is <strong>{bmi.toFixed(1)}</strong></>}
            </div>
          </div>
        </div>
        <label className="check">
          <input type="checkbox" checked={form.family_history}
                 onChange={(e) => set('family_history', e.target.checked)} />
          <span>A parent, brother or sister has diabetes</span>
        </label>
        <button className="btn" disabled={busy}>{busy ? 'Checking…' : 'Check my risk'}</button>
      </form>
    </div>
  )
}
