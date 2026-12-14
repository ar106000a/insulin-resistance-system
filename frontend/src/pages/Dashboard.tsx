// Overview: where you stand now, how it has moved, and what to do next.
import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import api, { errorMessage } from '../api/client'
import { AlertStrip, Empty, ErrorNotice, Insights, Loading, NextSteps } from '../components/Shared'
import { ALERTS_CHANGED } from '../components/Navbar'
import TrendChart from '../components/TrendChart'
import { Readings, RiskScale, Verdict } from '../components/RiskVisuals'
import type { DashboardResponse } from '../types'

function movement(points: number[]): string | undefined {
  if (points.length < 2) return undefined
  const diff = points[points.length - 1] - points[0]
  if (Math.abs(diff) < 3) return `Steady since your first check (${points.length} checks so far).`
  return `${diff > 0 ? 'Up' : 'Down'} ${Math.abs(diff)} points since your first check, across ${points.length} checks.`
}

export default function Dashboard() {
  const [data, setData] = useState<DashboardResponse | null>(null)
  const [error, setError] = useState('')
  const welcome = (useLocation().state as { welcome?: string } | null)?.welcome

  const load = useCallback(async () => {
    setError('')
    try {
      setData((await api.get<DashboardResponse>('/dashboard')).data)
    } catch (err) {
      setError(errorMessage(err))
    }
  }, [])

  useEffect(() => { load() }, [load])

  const dismiss = async (id: string) => {
    await api.post(`/alerts/${id}/read`)
    window.dispatchEvent(new Event(ALERTS_CHANGED))
    load()
  }

  if (error) return <div className="page"><ErrorNotice message={error} onRetry={load} /></div>
  if (!data) return <div className="page"><Loading /></div>

  const rec = data.latest_record
  const firstName = data.user_name.split(' ')[0]
  const scores = data.chart_data.map((p) => p.score)

  return (
    <div className="page">
      <div className="page-head">
        <h1>{firstName}, here is where you stand</h1>
      </div>
      {welcome && <div className="notice notice-ok" role="status">{welcome}</div>}

      {data.unread_alerts.map((a) => <AlertStrip key={a.id} alert={a} onDismiss={dismiss} />)}

      {!rec ? (
        <Empty title="No risk check yet"
               action={<Link to="/assessment" className="btn">Check my risk</Link>}>
          You need four numbers: your age, weight, height and a fasting blood glucose reading.
          It takes about a minute.
        </Empty>
      ) : (
        <>
          <section className="surface" aria-labelledby="now">
            <h2 id="now" className="sr-only">Latest result</h2>
            <Verdict record={rec} note={movement(scores)} />
            <RiskScale score={rec.risk_percent} past={scores.slice(0, -1)} />
            <p className="muted small">Small rings are your earlier checks.</p>
          </section>

          <div className="split split-wide">
            <section className="surface">
              <h2>Your readings</h2>
              <Readings glucose={rec.glucose} bmi={rec.bmi} />
              <div className="row mt">
                <Link to="/assessment" className="btn">Check again</Link>
                <Link to="/history" className="btn btn-quiet">See all checks</Link>
              </div>
            </section>
            <section className="surface">
              <h2>What to do next</h2>
              <NextSteps items={data.top_recommendations.slice(0, 3)} />
              {!rec.lifestyle && (
                <p className="mt small">
                  <Link to="/lifestyle">Add your eating, activity and sleep habits</Link> to tailor these steps.
                </p>
              )}
            </section>
          </div>

          <section className="surface">
            <h2>Risk over time</h2>
            <TrendChart data={data.chart_data} />
            <Insights items={data.insights} />
          </section>

          <p className="disclaimer">
            IR Detect estimates risk from a few measurements. It is not a diagnosis. Confirm any Medium
            or High result with a doctor, using a fasting insulin or HbA1c test.
          </p>
        </>
      )}
    </div>
  )
}
