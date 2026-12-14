// Two-column sign-in frame: what the product does on the left, the form on the right.
import type { ReactNode } from 'react'
import GlucoseDemo from './GlucoseDemo'
import Logo from './Logo'
import ThemeToggle from './ThemeToggle'

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="auth">
      <aside className="auth-intro">
        <div className="auth-top"><Logo /></div>
        <div className="auth-copy">
          <h1>Catch insulin resistance years before diabetes.</h1>
          <p>Four everyday measurements, placed on the same ranges a lab uses, with clear next steps.</p>
          <GlucoseDemo initial={104} />
        </div>
        <footer>A risk estimate, not a diagnosis. Confirm any Medium or High result with a doctor.</footer>
      </aside>
      <div className="auth-form">
        <div className="auth-top"><ThemeToggle /></div>
        <div className="auth-form-inner">{children}</div>
      </div>
    </div>
  )
}
