// Risk score over time, drawn over the Low / Medium / High zones.
import {
  Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { useChartColors } from '../context/ThemeContext'
import type { ChartPoint } from '../types'

export default function TrendChart({ data }: { data: ChartPoint[] }) {
  const c = useChartColors()
  if (data.length < 2) return <p className="muted">The chart appears after your second check.</p>

  function Dot(props: { cx?: number; cy?: number; payload?: ChartPoint }) {
    const { cx, cy, payload } = props
    if (cx == null || cy == null) return null
    return <circle cx={cx} cy={cy} r={4.5} fill={c[payload?.level ?? 'Low']} stroke={c.surface} strokeWidth={2} />
  }

  return (
    <ResponsiveContainer width="100%" height={240}>
      <AreaChart data={data} margin={{ top: 10, right: 8, bottom: 0, left: -22 }}>
        <defs>
          <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={c.accent} stopOpacity={0.22} />
            <stop offset="100%" stopColor={c.accent} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke={c.grid} />
        <ReferenceLine y={33} stroke={c.Medium} strokeDasharray="4 4" strokeOpacity={0.6} />
        <ReferenceLine y={66} stroke={c.High} strokeDasharray="4 4" strokeOpacity={0.6} />
        <XAxis dataKey="date" tick={{ fontSize: 12, fill: c.muted }} tickLine={false} axisLine={{ stroke: c.axis }} />
        <YAxis domain={[0, 100]} ticks={[0, 33, 66, 100]} tick={{ fontSize: 12, fill: c.muted }} tickLine={false} axisLine={false} />
        <Tooltip
          cursor={{ stroke: c.axis }}
          contentStyle={{ background: c.surface, border: `1px solid ${c.grid}`, borderRadius: 10, fontSize: 13, color: c.ink }}
          labelStyle={{ color: c.muted }}
          formatter={(v: number, _n, item) => [`${v} of 100, ${(item.payload as ChartPoint).level}`, 'Risk']}
        />
        <Area type="monotone" dataKey="score" stroke={c.accent} strokeWidth={2.5} fill="url(#trendFill)"
              dot={<Dot />} activeDot={{ r: 6 }} isAnimationActive={false} />
      </AreaChart>
    </ResponsiveContainer>
  )
}
