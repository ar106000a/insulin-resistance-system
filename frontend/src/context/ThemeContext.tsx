// Light / dark / follow-system colour theme, saved per browser.
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'

export type ThemePref = 'light' | 'dark' | 'system'
type Resolved = 'light' | 'dark'

interface ThemeState { pref: ThemePref; theme: Resolved; setPref: (p: ThemePref) => void }

const KEY = 'ir-theme'
const ThemeContext = createContext<ThemeState | null>(null)
const media = () => window.matchMedia('(prefers-color-scheme: dark)')

function readPref(): ThemePref {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'light' || v === 'dark' ? v : 'system'
  } catch { return 'system' }
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [pref, setPrefState] = useState<ThemePref>(readPref)
  const [systemDark, setSystemDark] = useState(() => media().matches)

  useEffect(() => {
    const m = media()
    const on = (e: MediaQueryListEvent) => setSystemDark(e.matches)
    m.addEventListener('change', on)
    return () => m.removeEventListener('change', on)
  }, [])

  const theme: Resolved = pref === 'system' ? (systemDark ? 'dark' : 'light') : pref

  useEffect(() => { document.documentElement.dataset.theme = theme }, [theme])

  const value = useMemo(() => ({
    pref,
    theme,
    setPref: (p: ThemePref) => {
      setPrefState(p)
      try { if (p === 'system') localStorage.removeItem(KEY); else localStorage.setItem(KEY, p) } catch { /* private mode */ }
    },
  }), [pref, theme])

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

export function useTheme(): ThemeState {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used inside ThemeProvider')
  return ctx
}

/** Concrete colours for SVG charts, which can't read CSS variables reliably. */
export const CHART = {
  light: { ink: '#141413', muted: '#73726c', grid: '#e8e6dc', axis: '#d1cfc5', surface: '#ffffff',
           Low: '#4f8a6b', Medium: '#c8902e', High: '#b5443b', accent: '#c96442' },
  dark: { ink: '#faf9f5', muted: '#a3a199', grid: '#3a3936', axis: '#4a4945', surface: '#30302e',
          Low: '#6fb08a', Medium: '#e0aa4c', High: '#e0675c', accent: '#d97757' },
}

export function useChartColors() {
  return CHART[useTheme().theme]
}
