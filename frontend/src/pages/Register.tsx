// FR-PR-06: Patient Registration (UC-04)
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import api, { errorMessage } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type { AuthResponse } from '../types'
import AuthLayout from '../components/AuthLayout'
import { ErrorNotice } from '../components/Shared'

export default function Register() {
  const [form, setForm] = useState({
    name: '', email: '', password: '', age: '', gender: 'female', contact_number: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { startSession } = useAuth()
  const navigate = useNavigate()

  const set = (k: string, v: string) => setForm((f) => ({ ...f, [k]: v }))

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(''); setBusy(true)
    try {
      const { data } = await api.post<AuthResponse>('/auth/register', {
        ...form, age: Number(form.age),
      })
      startSession(data)
      navigate('/', { replace: true, state: { welcome: data.message } })
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout>
      <h2>Create your account</h2>
      <p>Your checks are saved so you can see whether your risk is rising or falling.</p>
      {error && <ErrorNotice message={error} />}
      <form onSubmit={submit}>
        <div className="field">
          <label htmlFor="reg-name">Full name</label>
          <input id="reg-name" required minLength={2} autoComplete="name" value={form.name}
                 onChange={(e) => set('name', e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="reg-email">Email</label>
          <input id="reg-email" type="email" required autoComplete="email" value={form.email}
                 onChange={(e) => set('email', e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="reg-password">Password</label>
          <input id="reg-password" type="password" required minLength={8} autoComplete="new-password" value={form.password}
                 onChange={(e) => set('password', e.target.value)} aria-describedby="pw-hint" />
          <div className="hint" id="pw-hint">At least 8 characters, including a letter and a number.</div>
        </div>
        <div className="fields-2">
          <div className="field">
            <label htmlFor="reg-age">Age</label>
            <input id="reg-age" type="number" inputMode="numeric" required min={10} max={120} value={form.age}
                   onChange={(e) => set('age', e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="reg-gender">Gender</label>
            <select id="reg-gender" value={form.gender} onChange={(e) => set('gender', e.target.value)}>
              <option value="female">Female</option>
              <option value="male">Male</option>
              <option value="other">Other</option>
            </select>
          </div>
        </div>
        <div className="field">
          <label htmlFor="reg-contact">Phone number</label>
          <input id="reg-contact" type="tel" required autoComplete="tel" value={form.contact_number}
                 onChange={(e) => set('contact_number', e.target.value)} aria-describedby="tel-hint" />
          <div className="hint" id="tel-hint">Stored encrypted. Only you can see it.</div>
        </div>
        <button className="btn btn-block" disabled={busy}>{busy ? 'Creating account…' : 'Create account'}</button>
      </form>
      <p className="auth-switch">Already have an account? <Link to="/login">Log in</Link></p>
    </AuthLayout>
  )
}
