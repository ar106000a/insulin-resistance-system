// Alerts: raised when a new check puts you in a higher risk band than before.
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api, { errorMessage } from '../api/client'
import { AlertStrip, Empty, ErrorNotice, Loading } from '../components/Shared'
import { ALERTS_CHANGED } from '../components/Navbar'
import type { AlertsResponse } from '../types'

export default function Alerts() {
  const [data, setData] = useState<AlertsResponse | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setError('')
    try {
      setData((await api.get<AlertsResponse>('/alerts')).data)
    } catch (err) {
      setError(errorMessage(err))
    }
  }, [])

  useEffect(() => { load() }, [load])

  const changed = () => { window.dispatchEvent(new Event(ALERTS_CHANGED)); load() }
  const dismiss = async (id: string) => { await api.post(`/alerts/${id}/read`); changed() }
  const dismissAll = async () => { await api.post('/alerts/read-all'); changed() }

  if (error) return <div className="page"><ErrorNotice message={error} onRetry={load} /></div>
  if (!data) return <div className="page"><Loading /></div>

  return (
    <div className="page" style={{ maxWidth: 840 }}>
      <div className="page-head">
        <div className="surface-head" style={{ marginBottom: 0 }}>
          <h1>Alerts</h1>
          {data.unread_count > 0 && (
            <button className="btn btn-quiet btn-sm" onClick={dismissAll}>Dismiss all</button>
          )}
        </div>
        <p>You get an alert when a new check puts you in a higher risk band than your recent checks.
          Small one-off changes don't trigger one.</p>
      </div>

      {data.alerts.length === 0 ? (
        <Empty title="No alerts" action={<Link to="/assessment" className="btn">Check my risk</Link>}>
          Your risk hasn't moved into a higher band. Check again every four weeks or so to keep watching it.
        </Empty>
      ) : (
        data.alerts.map((a) => <AlertStrip key={a.id} alert={a} onDismiss={dismiss} />)
      )}
    </div>
  )
}
