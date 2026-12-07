import { AreaChart, Area, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

export default function SolverChart({ points }: { points: { step: number; change: number }[] }) {
  return <ResponsiveContainer width="100%" height={180}><AreaChart data={points}><CartesianGrid stroke="#254058" strokeDasharray="3 3"/><XAxis dataKey="step" stroke="#8294a6"/><YAxis stroke="#8294a6"/><Tooltip/><Area dataKey="change" stroke="#4abbee" fill="#1b5975"/></AreaChart></ResponsiveContainer>
}
