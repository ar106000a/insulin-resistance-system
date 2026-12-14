// History: every risk check, newest first, with the full report behind each row.
import { Fragment, useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api, { downloadFile, errorMessage } from '../api/client'
import { Empty, ErrorNotice, Insights, Loading, NextSteps, fmtDate } from '../components/Shared'
import TrendChart from '../components/TrendChart'
import { FactorList, RiskLabel } from '../components/RiskVisuals'
import type { HistoryResponse } from '../types'

const TREND: Record<string, string> = {
  Increasing: 'rising', Decreasing: 'falling', Stable: 'steady',
}

export default function History() {
  const [data, setData] = useState<HistoryResponse | null>(null)
  const [error, setError] = useState('')
  const [openId, setOpenId] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [actionError, setActionError] = useState('')

  const load = useCallback(() => {
    setError('')
    api.get<HistoryResponse>('/history')
      .then((r) => setData(r.data))
      .catch((err) => setError(errorMessage(err)))
  }, [])

  useEffect(() => { load() }, [load])

  const pdf = async (id: string, date: string) => {
    setBusyId(id); setActionError('')
    try { await downloadFile(`/history/${id}/report.pdf`, `ir-report-${date.slice(0, 10)}.pdf`) }
    catch (err) { setActionError(errorMessage(err)) }
    finally { setBusyId(null) }
  }

  const remove = async (id: string, date: string) => {
    if (!window.confirm(`Delete the check from ${fmtDate(date)}? This can't be undone.`)) return
    setBusyId(id); setActionError('')
    try { await api.delete(`/history/${id}`); setOpenId(null); load() }
    catch (err) { setActionError(errorMessage(err)) }
    finally { setBusyId(null) }
  }

  if (error) return <div className="page"><ErrorNotice message={error} onRetry={load} /></div>
  if (!data) return <div className="page"><Loading /></div>

  const s = data.summary
  if (s.total_assessments === 0) {
    return (
      <div className="page">
        <Empty title="No checks yet" action={<Link to="/assessment" className="btn">Check my risk</Link>}>
          Each risk check you do is saved here, so you can see whether your risk is rising or falling.
        </Empty>
      </div>
    )
  }

  const toggle = (id: string) => setOpenId(openId === id ? null : id)

  return (
    <div className="page">
      <div className="page-head">
        <h1>History</h1>
        <p>
          {s.total_assessments} {s.total_assessments === 1 ? 'check' : 'checks'}, risk {TREND[s.trend] ?? s.trend.toLowerCase()}.
          {s.average_score !== null && <> Average score {Math.round(s.average_score * 100)} of 100.</>}
        </p>
      </div>
      {actionError && <ErrorNotice message={actionError} />}

      <section className="surface">
        <h2>Risk over time</h2>
        <TrendChart data={data.chart_data} />
        <Insights items={data.insights} />
      </section>

      <section className="surface">
        <h2>All checks</h2>
        <p className="muted small" style={{ marginBottom: 12 }}>Select a check to see its full report or download it as a PDF.</p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Date</th><th>Risk</th><th className="num">Score</th>
                <th className="num">Glucose</th><th className="num">BMI</th><th>Family history</th>
              </tr>
            </thead>
            <tbody>
              {data.records.map((r) => (
                <Fragment key={r.id}>
                  <tr className="expandable" tabIndex={0} aria-expanded={openId === r.id}
                      onClick={() => toggle(r.id)}
                      onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(r.id) } }}>
                    <td className="nowrap"><span className="disclosure" aria-hidden>›</span> {fmtDate(r.created_at)}</td>
                    <td><RiskLabel level={r.risk_level} /></td>
                    <td className="num">{r.risk_percent}</td>
                    <td className="num nowrap">{Math.round(r.glucose)} mg/dL</td>
                    <td className="num">{r.bmi.toFixed(1)}</td>
                    <td>{r.family_history ? 'Yes' : 'No'}</td>
                  </tr>
                  {openId === r.id && (
                    <tr className="detail">
                      <td colSpan={6}>
                        <p style={{ marginBottom: 20 }}>{r.explanation}</p>
                        <div className="split">
                          <div>
                            <h3 style={{ marginBottom: 8 }}>What moved the score</h3>
                            <FactorList factors={r.factors} />
                            {r.lifestyle && (
                              <p className="muted small mt">
                                Habits recorded: {r.lifestyle.diet_type} diet, {r.lifestyle.activity_level} activity,{' '}
                                {r.lifestyle.sleep_hours} hours of sleep (habit score {r.lifestyle.lifestyle_score}).
                              </p>
                            )}
                          </div>
                          <div>
                            <h3 style={{ marginBottom: 12 }}>Advice given</h3>
                            <NextSteps items={r.recommendations.slice(0, 3)} />
                          </div>
                        </div>
                        <div className="row mt">
                          <button className="btn btn-sm" disabled={busyId === r.id} onClick={() => pdf(r.id, r.created_at)}>
                            {busyId === r.id ? 'Preparing…' : 'Download PDF report'}
                          </button>
                          <button className="btn btn-sm btn-danger-quiet" disabled={busyId === r.id}
                                  onClick={() => remove(r.id, r.created_at)}>Delete this check</button>
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
