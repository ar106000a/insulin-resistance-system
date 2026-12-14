// Health Administrator console (SRS §2.1.1, §2.3): system monitoring, AI model
// management and parameters, aggregated data review. No patient-level health data.
import { useCallback, useEffect, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import api, { errorMessage } from '../api/client'
import { useChartColors } from '../context/ThemeContext'
import { ErrorNotice as ErrorBox, Loading as Spinner } from '../components/Shared'
import type { AdminStats, AdminUserRow, AIModelInfo, AuditRow, SystemSettingRow } from '../types'

type Tab = 'overview' | 'models' | 'parameters' | 'users' | 'audit'
const TABS: [Tab, string][] = [
  ['overview', 'Overview'], ['models', 'Models'], ['parameters', 'Settings'],
  ['users', 'Accounts'], ['audit', 'Audit log'],
]

function useLoad<T>(url: string, params?: Record<string, unknown>) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const key = JSON.stringify(params ?? {})
  const load = useCallback(() => {
    setError('')
    api.get<T>(url, { params }).then((r) => setData(r.data)).catch((e) => setError(errorMessage(e)))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url, key])
  useEffect(() => { load() }, [load])
  return { data, error, load }
}

const pct = (v: number | null | undefined) => (v == null ? 'n/a' : `${(v * 100).toFixed(1)}%`)
const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : 'Never')

function Overview() {
  const { data, error, load } = useLoad<AdminStats>('/admin/stats')
  const c = useChartColors()
  if (error) return <ErrorBox message={error} onRetry={load} />
  if (!data) return <Spinner />
  const a = data.assessments
  const dist = (['Low', 'Medium', 'High'] as const).map((lv) => ({ level: lv, count: a.risk_distribution[lv] }))
  return (
    <>
      <section className="surface">
        <dl className="facts">
          <div><dt>Patients</dt><dd>{data.users.patients}</dd></div>
          <div><dt>Active in the last 30 days</dt><dd>{data.users.active_30d}</dd></div>
          <div><dt>Risk checks</dt><dd>{a.total} <span className="muted small">({a.last_30d} in 30 days)</span></dd></div>
          <div><dt>Alerts raised</dt><dd>{data.alerts.total} <span className="muted small">({data.alerts.critical} critical)</span></dd></div>
        </dl>
      </section>
      <div className="split">
        <div className="surface">
          <h2>Risk levels across all checks</h2>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={dist} margin={{ left: -18 }}>
              <CartesianGrid vertical={false} stroke={c.grid} />
              <XAxis dataKey="level" tick={{ fill: c.muted, fontSize: 12 }} axisLine={{ stroke: c.axis }} tickLine={false} /><YAxis allowDecimals={false} tick={{ fill: c.muted, fontSize: 12 }} axisLine={false} tickLine={false} /><Tooltip cursor={{ fill: c.grid, opacity: 0.4 }} contentStyle={{ background: c.surface, border: `1px solid ${c.grid}`, borderRadius: 10, color: c.ink }} />
              <Bar dataKey="count" name="Checks" maxBarSize={56} radius={[6, 6, 0, 0]} isAnimationActive={false}>
                {dist.map((d) => <Cell key={d.level} fill={c[d.level]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="muted small">Average risk score {a.avg_risk_score != null ? Math.round(a.avg_risk_score * 100) : 'n/a'} of 100,
            BMI {a.avg_bmi ?? 'n/a'}, fasting glucose {a.avg_glucose ?? 'n/a'} mg/dL.</p>
        </div>
        <div className="surface">
          <h2>Checks per day, last 30 days</h2>
          {a.daily_30d.length === 0 ? <p className="muted">No checks in the last 30 days.</p> : (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={a.daily_30d} margin={{ left: -18 }}>
                <CartesianGrid vertical={false} stroke={c.grid} />
                <XAxis dataKey="date" tickFormatter={(d: string) => d.slice(5)} tick={{ fill: c.muted, fontSize: 12 }} axisLine={{ stroke: c.axis }} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fill: c.muted, fontSize: 12 }} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: c.grid, opacity: 0.4 }} contentStyle={{ background: c.surface, border: `1px solid ${c.grid}`, borderRadius: 10, color: c.ink }} />
                <Legend iconType="circle" wrapperStyle={{ fontSize: 12, color: c.muted }} />
                {(['Low', 'Medium', 'High'] as const).map((lv) => (
                  <Bar key={lv} dataKey={lv} stackId="r" maxBarSize={28} fill={c[lv]} isAnimationActive={false} />
                ))}
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>
      <section className="surface">
        <h2>System</h2>
        <dl className="kv">
          <dt>Database</dt><dd>{data.system.database}</dd>
          <dt>Prediction cache</dt><dd>{data.system.cache}</dd>
          <dt>Background tasks</dt><dd>{data.system.async_tasks}</dd>
          <dt>Checks served by the backup rules</dt><dd>{a.fallback_used}</dd>
          <dt>Unread patient alerts</dt><dd>{data.alerts.unread}</dd>
        </dl>
      </section>
    </>
  )
}

function Models() {
  const { data, error, load } = useLoad<AIModelInfo[]>('/admin/models')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const act = async (fn: () => Promise<string>) => {
    setBusy(true); setNote('')
    try { setNote(await fn()); load() } catch (e) { setNote(errorMessage(e)) } finally { setBusy(false) }
  }
  if (error) return <ErrorBox message={error} onRetry={load} />
  if (!data) return <Spinner />
  return (
    <section className="surface">
      <div className="surface-head">
        <h2>Prediction models</h2>
        <div className="row">
          <button className="btn btn-sm btn-quiet" onClick={load}>Refresh list</button>
          <button className="btn btn-sm" disabled={busy} onClick={() => act(async () => {
            const { data: r } = await api.post<{ status: string }>('/admin/models/retrain')
            return `Retraining ${r.status}. The new model appears here when training finishes, usually within 30 seconds. Review its scores before you activate it.`
          })}>Retrain model</button>
        </div>
      </div>
      {note && <div className="notice notice-info">{note}</div>}
      {data.length === 0 ? <p className="muted">No models yet. The backup rules are answering every check.</p> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Version</th><th>Algorithm</th><th className="num">Test accuracy</th><th className="num">Macro-F1</th>
              <th className="num">CV macro-F1</th><th>Top feature</th><th>Registered</th><th /></tr></thead>
            <tbody>
              {data.map((m) => {
                const top = Object.entries(m.feature_importances).sort((x, y) => y[1] - x[1])[0]
                return (
                  <tr key={m.id}>
                    <td><code>{m.version}</code></td>
                    <td>{m.algorithm}</td>
                    <td className="num">{pct(m.accuracy)}</td>
                    <td className="num">{pct(m.macro_f1)}</td>
                    <td className="num">{pct(m.cv_macro_f1)}</td>
                    <td>{top ? `${top[0]} (${Math.round(top[1] * 100)}%)` : 'n/a'}</td>
                    <td>{when(m.registered_at)}</td>
                    <td>{m.is_active ? <span className="status ok">In use</span> : (
                      <button className="btn btn-sm btn-quiet" disabled={busy}
                              onClick={() => act(async () => { await api.post(`/admin/models/${m.id}/activate`); return `Model ${m.version} is now in use.` })}>
                        Use this model</button>
                    )}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {data[0]?.limitation && <p className="disclaimer">Trained on {data[0].dataset}. {data[0].limitation}</p>}
    </section>
  )
}

function Parameters() {
  const { data, error, load } = useLoad<SystemSettingRow[]>('/admin/settings')
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [note, setNote] = useState<{ key: string; text: string; ok: boolean } | null>(null)
  if (error) return <ErrorBox message={error} onRetry={load} />
  if (!data) return <Spinner />
  const save = async (key: string) => {
    try {
      await api.put(`/admin/settings/${key}`, { value: Number(draft[key]) })
      setNote({ key, text: 'Saved.', ok: true }); load()
    } catch (e) { setNote({ key, text: errorMessage(e), ok: false }) }
  }
  return (
    <section className="surface">
      <h2 style={{ marginBottom: 4 }}>Prediction and alert settings</h2>
      <p className="muted" style={{ marginBottom: 8 }}>Changes apply straight away to new checks and to the scheduled alert sweep.</p>
      {data.map((s) => (
        <div className="param" key={s.key}>
          <div>
            <div className="label">{s.description}</div>
            <div className="muted small"><code>{s.key}</code>. Between {s.min} and {s.max}; default {s.default}.</div>
            {note?.key === s.key && <div className={`status ${note.ok ? 'ok' : 'bad'}`}>{note.text}</div>}
          </div>
          <div className="param-edit">
            <input className="input" type="number" step="any" min={s.min} max={s.max} aria-label={s.description}
                   value={draft[s.key] ?? String(s.value)}
                   onChange={(e) => setDraft({ ...draft, [s.key]: e.target.value })} />
            <button className="btn btn-sm" disabled={draft[s.key] === undefined || Number(draft[s.key]) === s.value}
                    onClick={() => save(s.key)}>Save</button>
          </div>
        </div>
      ))}
    </section>
  )
}

function Users() {
  const [q, setQ] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const { data, error, load } = useLoad<{ total: number; page_size: number; items: AdminUserRow[] }>(
    '/admin/users', { q: query, page })
  const [note, setNote] = useState('')
  const patch = async (id: string, body: Partial<AdminUserRow>) => {
    setNote('')
    try { await api.patch(`/admin/users/${id}`, body); load() } catch (e) { setNote(errorMessage(e)) }
  }
  return (
    <section className="surface">
      <div className="surface-head">
        <h2>Accounts</h2>
        <form onSubmit={(e) => { e.preventDefault(); setPage(1); setQuery(q) }} className="row">
          <input className="input" style={{ width: 240 }} placeholder="Email contains" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search accounts by email" />
          <button className="btn btn-sm">Search</button>
        </form>
      </div>
      {note && <ErrorBox message={note} />}
      {error && <ErrorBox message={error} onRetry={load} />}
      {!data ? <Spinner /> : (
        <>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Email</th><th>Role</th><th>Status</th><th className="num">Checks</th><th>Last login</th><th>Joined</th><th /></tr></thead>
              <tbody>
                {data.items.map((u) => (
                  <tr key={u.id}>
                    <td>{u.email}</td>
                    <td>{u.role}</td>
                    <td>{!u.is_active ? <span className="status bad">Disabled</span>
                      : u.locked ? <span className="status warn">Locked</span>
                      : <span className="status ok">Active</span>}</td>
                    <td className="num">{u.assessments}</td>
                    <td>{when(u.last_login_at)}</td>
                    <td>{new Date(u.created_at).toLocaleDateString()}</td>
                    <td className="nowrap">
                      <button className="btn btn-sm btn-quiet" onClick={() => patch(u.id, { is_active: !u.is_active })}>
                        {u.is_active ? (u.locked ? 'Unlock' : 'Disable') : 'Enable'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pager">
            <button className="btn btn-sm btn-quiet" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
            <span className="muted small">Page {page} of {Math.max(1, Math.ceil(data.total / data.page_size))}, {data.total} accounts</span>
            <button className="btn btn-sm btn-quiet" disabled={page * data.page_size >= data.total} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        </>
      )}
    </section>
  )
}

function Audit() {
  const [action, setAction] = useState('')
  const { data, error, load } = useLoad<AuditRow[]>('/admin/audit-logs', { action, limit: 200 })
  const actions = ['', 'login', 'login_failed', 'account_locked', 'register', 'predict', 'report_download',
    'data_export', 'account_deleted', 'model_activated', 'model_retrain_requested', 'setting_changed', 'user_updated']
  return (
    <section className="surface">
      <div className="surface-head">
        <h2>Audit log</h2>
        <select className="input" value={action} onChange={(e) => setAction(e.target.value)} aria-label="Filter by action" style={{ maxWidth: 240 }}>
          {actions.map((a) => <option key={a} value={a}>{a ? a.replace(/_/g, ' ') : 'All actions'}</option>)}
        </select>
      </div>
      {error && <ErrorBox message={error} onRetry={load} />}
      {!data ? <Spinner /> : (
        <div className="table-wrap">
          <table>
            <thead><tr><th>Time</th><th>Action</th><th>User</th><th>IP</th><th>Detail</th></tr></thead>
            <tbody>
              {data.map((r) => (
                <tr key={r.id}>
                  <td className="nowrap">{when(r.created_at)}</td>
                  <td><code>{r.action}</code></td>
                  <td><code>{r.user_id?.slice(0, 8) ?? 'none'}</code></td>
                  <td>{r.ip_address}</td>
                  <td className="muted">{r.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export default function Admin() {
  const [tab, setTab] = useState<Tab>('overview')
  return (
    <div className="page">
      <div className="page-head">
        <h1>Administration</h1>
        <p>System health, prediction models and totals across all patients. Individual health records are never shown here.</p>
      </div>
      <div className="tabs" role="tablist">
        {TABS.map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id}
                  onClick={() => setTab(id)}>{label}</button>
        ))}
      </div>
      {tab === 'overview' && <Overview />}
      {tab === 'models' && <Models />}
      {tab === 'parameters' && <Parameters />}
      {tab === 'users' && <Users />}
      {tab === 'audit' && <Audit />}
    </div>
  )
}
