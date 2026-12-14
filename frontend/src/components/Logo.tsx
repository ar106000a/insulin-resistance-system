// Wordmark: a drop (a blood reading) with a marker resting on a range line.
import { Link } from 'react-router-dom'

export function LogoMark() {
  return (
    <svg viewBox="0 0 32 32" aria-hidden>
      <path d="M16 3.5c4.6 5.6 9 10.6 9 15.6a9 9 0 0 1-18 0c0-5 4.4-10 9-15.6Z" fill="var(--accent)" />
      <path d="M10.5 20.5h11" stroke="var(--accent-ink)" strokeWidth="1.8" strokeLinecap="round" opacity="0.9" />
      <circle cx="18.5" cy="20.5" r="2.6" fill="var(--accent-ink)" />
    </svg>
  )
}

export default function Logo({ to = '/' }: { to?: string }) {
  return (
    <Link to={to} className="wordmark" aria-label="IR Detect home">
      <LogoMark />
      IR Detect
    </Link>
  )
}
