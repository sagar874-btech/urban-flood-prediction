import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const axis = { stroke: '#A6C5C0', fontSize: 11, tickLine: false as const }
const tip = { contentStyle: { background: '#062827', border: '1px solid rgba(0,229,195,.3)', borderRadius: 8, color: '#E7FFF9' }, cursor: { fill: 'rgba(0,229,195,.08)' } }

export function BarSeries({ data, x, y, unit = 'mm', color = '#00E5C3', height = 240 }: { data: any[]; x: string; y: string; unit?: string; color?: string; height?: number }) {
  return <div style={{ height }} role="img" aria-label={`${y} by ${x}`}><ResponsiveContainer><BarChart data={data}><CartesianGrid stroke="rgba(0,229,195,.1)" vertical={false} /><XAxis dataKey={x} {...axis} minTickGap={24} /><YAxis {...axis} width={36} /><Tooltip {...tip} formatter={(v: any) => [`${v} ${unit}`, y]} /><Bar dataKey={y} fill={color} radius={[3, 3, 0, 0]} /></BarChart></ResponsiveContainer></div>
}
export function LineSeries({ data, x, y, color = '#00E5C3', height = 240 }: { data: any[]; x: string; y: string; color?: string; height?: number }) {
  return <div style={{ height }} role="img" aria-label={`${y} over ${x}`}><ResponsiveContainer><LineChart data={data}><CartesianGrid stroke="rgba(0,229,195,.1)" vertical={false} /><XAxis dataKey={x} {...axis} minTickGap={30} /><YAxis {...axis} width={36} /><Tooltip {...tip} /><Line type="monotone" dataKey={y} stroke={color} strokeWidth={2} dot={false} /></LineChart></ResponsiveContainer></div>
}
export function HBars({ data, height = 280 }: { data: { name: string; value: number }[]; height?: number }) {
  return <div style={{ height }} role="img" aria-label="Feature importance"><ResponsiveContainer><BarChart data={data} layout="vertical" margin={{ left: 40 }}><CartesianGrid stroke="rgba(0,229,195,.1)" horizontal={false} /><XAxis type="number" {...axis} /><YAxis type="category" dataKey="name" {...axis} width={130} /><Tooltip {...tip} /><Bar dataKey="value" fill="#00E5C3" radius={[0, 3, 3, 0]} /></BarChart></ResponsiveContainer></div>
}
