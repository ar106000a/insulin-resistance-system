// Account settings: profile, password, data export and account deletion
// (HIPAA-like data rights: access, portability, erasure).
import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import api, { errorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type { User } from '../types'
import { fmtDate } from '../components/Shared'

export default function Profile() {
  const { user, updateUser, clearSession, isAdmin } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    name: user?.name ?? '', age: String(user?.age ?? ''), gender: user?.gender ?? 'other',
    contact_number: user?.contact_number ?? '',
  })
  const [pw, setPw] = useState({ current_password: '', new_password: '', confirm: '' })
  const [delPw, setDelPw] = useState('')
  const [msg, setMsg] = useState<{ kind: 'ok' | 'err'; text: string; where: string } | null>(null)
  const [busy, setBusy] = useState('')

  const run = async (where: string, fn: () => Promise<string>) => {
    setBusy(where); setMsg(null)
    try { setMsg({ kind: 'ok', text: await fn(), where }) }
    catch (err) { setMsg({ kind: 'err', text: errorMessage(err), where }) }
    finally { setBusy('') }
  }

  const saveProfile = (e: FormEvent) => {
    e.preventDefault()
    run('profile', async () => {
      const { data } = await api.patch<User>('/account', { ...form, age: Number(form.age) })
      updateUser(data)
      return 'Profile updated.'
    })
  }

  const changePassword = (e: FormEvent) => {
    e.preventDefault()
    if (pw.new_password !== pw.confirm) {
      setMsg({ kind: 'err', text: 'New passwords do not match.', where: 'password' })
      return
    }
    run('password', async () => {
      await api.post('/account/password', { current_password: pw.current_password, new_password: pw.new_password })
      setPw({ current_password: '', new_password: '', confirm: '' })
      return 'Password changed. Other devices have been signed out.'
    })
  }

  const exportData = () => run('export', async () => {
    const { data } = await api.get('/account/export')
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `ir-detect-my-data-${new Date().toISOString().slice(0, 10)}.json`
    a.click()
    URL.revokeObjectURL(a.href)
    return 'Your data export has been downloaded.'
  })

  const deleteAccount = (e: FormEvent) => {
    e.preventDefault()
    if (!window.confirm('Delete your account and every saved check? This can\'t be undone.')) return
    run('delete', async () => {
      await api.delete('/account', { data: { password: delPw } })
      clearSession()
      navigate('/login', { replace: true })
      return 'Account deleted.'
    })
  }

  const note = (where: string) => msg?.where === where && (
    <div className={`notice ${msg.kind === 'ok' ? 'notice-ok' : 'notice-error'}`} role={msg.kind === 'ok' ? 'status' : 'alert'}>
      {msg.text}
    </div>
  )

  return (
    <div className="page">
      <div className="page-head">
        <h1>Account</h1>
        <p>Signed in as {user?.email}{user && <>, member since {fmtDate(user.created_at)}</>}.</p>
      </div>

      <div className="split">
        <form className="surface" onSubmit={saveProfile}>
          <h2>Profile</h2>
          {note('profile')}
          <div className="field">
            <label htmlFor="p-name">Full name</label>
            <input id="p-name" required minLength={2} value={form.name}
                   onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="fields-2">
            <div className="field">
              <label htmlFor="p-age">Age</label>
              <input id="p-age" type="number" min={10} max={120} required value={form.age}
                     onChange={(e) => setForm({ ...form, age: e.target.value })} />
            </div>
            <div className="field">
              <label htmlFor="p-gender">Gender</label>
              <select id="p-gender" value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })}>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="p-contact">Phone number</label>
            <input id="p-contact" type="tel" required value={form.contact_number}
                   onChange={(e) => setForm({ ...form, contact_number: e.target.value })} />
            <div className="hint">Your name and phone number are stored encrypted.</div>
          </div>
          <button className="btn" disabled={busy === 'profile'}>{busy === 'profile' ? 'Saving…' : 'Save profile'}</button>
        </form>

        <form className="surface" onSubmit={changePassword}>
          <h2>Change password</h2>
          {note('password')}
          <div className="field">
            <label htmlFor="pw-cur">Current password</label>
            <input id="pw-cur" type="password" required autoComplete="current-password" value={pw.current_password}
                   onChange={(e) => setPw({ ...pw, current_password: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="pw-new">New password</label>
            <input id="pw-new" type="password" required minLength={8} autoComplete="new-password" value={pw.new_password}
                   onChange={(e) => setPw({ ...pw, new_password: e.target.value })} />
            <div className="hint">At least 8 characters with a letter and a number.</div>
          </div>
          <div className="field">
            <label htmlFor="pw-confirm">Confirm new password</label>
            <input id="pw-confirm" type="password" required autoComplete="new-password" value={pw.confirm}
                   onChange={(e) => setPw({ ...pw, confirm: e.target.value })} />
          </div>
          <button className="btn" disabled={busy === 'password'}>{busy === 'password' ? 'Updating…' : 'Change password'}</button>
        </form>
      </div>

      {!isAdmin && (
        <div className="split">
          <div className="surface">
            <h2>Your data</h2>
            {note('export')}
            <p className="muted">Download everything IR Detect stores about you: your profile, every check,
              your habits, the advice you were given and your alerts. It comes as a JSON file.</p>
            <button className="btn btn-quiet mt" onClick={exportData} disabled={busy === 'export'}>
              Download my data
            </button>
          </div>

          <form className="surface" onSubmit={deleteAccount}>
            <h2>Delete account</h2>
            {note('delete')}
            <p className="muted">Removes your account and every saved check for good. This can't be undone.</p>
            <div className="field mt">
              <label htmlFor="del-pw">Confirm with your password</label>
              <input id="del-pw" type="password" required autoComplete="current-password" value={delPw}
                     onChange={(e) => setDelPw(e.target.value)} />
            </div>
            <button className="btn btn-danger" disabled={busy === 'delete'}>Delete my account</button>
          </form>
        </div>
      )}
    </div>
  )
}
