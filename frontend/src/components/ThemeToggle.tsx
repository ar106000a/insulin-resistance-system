// Three-way switch: light, dark, or follow the device setting.
import { useTheme, type ThemePref } from '../context/ThemeContext'

const OPTIONS: { v: ThemePref; label: string; icon: JSX.Element }[] = [
  { v: 'light', label: 'Light', icon: (
    <svg viewBox="0 0 20 20" aria-hidden><circle cx="10" cy="10" r="3.5" /><path d="M10 2v2M10 16v2M2 10h2M16 10h2M4.3 4.3l1.4 1.4M14.3 14.3l1.4 1.4M4.3 15.7l1.4-1.4M14.3 5.7l1.4-1.4" /></svg>) },
  { v: 'system', label: 'Match device', icon: (
    <svg viewBox="0 0 20 20" aria-hidden><rect x="2.5" y="3.5" width="15" height="10" rx="1.5" /><path d="M7 17h6M10 13.5V17" /></svg>) },
  { v: 'dark', label: 'Dark', icon: (
    <svg viewBox="0 0 20 20" aria-hidden><path d="M16.5 12.2A7 7 0 0 1 7.8 3.5a7 7 0 1 0 8.7 8.7Z" /></svg>) },
]

export default function ThemeToggle() {
  const { pref, setPref } = useTheme()
  return (
    <div className="theme-toggle" role="radiogroup" aria-label="Colour theme">
      {OPTIONS.map((o) => (
        <button key={o.v} type="button" role="radio" aria-checked={pref === o.v} title={o.label}
                aria-label={o.label} onClick={() => setPref(o.v)}>
          {o.icon}
        </button>
      ))}
    </div>
  )
}
