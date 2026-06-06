import { useEffect, useState } from 'react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { api } from '../api'
import type { EvalSuite, Model, ModelHistory } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'

export default function Trends() {
  const [suites, setSuites] = useState<EvalSuite[]>([])
  const [models, setModels] = useState<Model[]>([])
  const [histories, setHistories] = useState<ModelHistory[]>([])
  const [selectedSuite, setSelectedSuite] = useState<number | null>(null)
  const [selectedMetric, setSelectedMetric] = useState<string>('token_overlap')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.suites.list(), api.models.list()]).then(([s, m]) => {
      setSuites(s)
      setModels(m)
      if (s.length > 0) setSelectedSuite(s[0].id)
      Promise.all(m.map(model => api.comparisons.byModel(model.id))).then(h => {
        setHistories(h)
        setLoading(false)
      })
    })
  }, [])

  if (loading) return <LoadingSpinner />

  const allMetrics = new Set<string>()
  histories.forEach(h => h.trends.forEach(t => t.points.forEach(p => allMetrics.add(p.metric_name))))
  const metricOptions = Array.from(allMetrics)

  type ChartRow = Record<string, unknown>
  const chartData: ChartRow[] = []
  const dateMap = new Map<string, ChartRow>()

  histories.forEach(history => {
    const trend = history.trends.find(t => t.suite_id === selectedSuite)
    if (!trend) return
    const relevantPoints = trend.points.filter(p => p.metric_name === selectedMetric)
    relevantPoints.forEach(point => {
      const dateKey = new Date(point.started_at).toLocaleDateString()
      if (!dateMap.has(dateKey)) {
        dateMap.set(dateKey, { date: dateKey })
      }
      const row = dateMap.get(dateKey)!
      row[history.model_name] = point.avg_score
    })
  })
  dateMap.forEach(row => chartData.push(row))
  chartData.sort((a, b) => String(a.date).localeCompare(String(b.date)))

  const colors = ['#6366f1', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6']

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Score Trends</h1>

      <div className="flex gap-4 flex-wrap">
        <div>
          <label className="text-sm text-gray-500 block mb-1">Suite</label>
          <select
            className="border rounded px-3 py-1.5 text-sm"
            value={selectedSuite || ''}
            onChange={e => setSelectedSuite(Number(e.target.value))}
          >
            {suites.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>
        <div>
          <label className="text-sm text-gray-500 block mb-1">Metric</label>
          <select
            className="border rounded px-3 py-1.5 text-sm"
            value={selectedMetric}
            onChange={e => setSelectedMetric(e.target.value)}
          >
            {metricOptions.map(m => <option key={m} value={m}>{m}</option>)}
          </select>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow p-4" style={{ height: 400 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" />
            <YAxis domain={[0, 1]} />
            <Tooltip />
            <Legend />
            {models.map((model, i) => (
              <Line
                key={model.id}
                type="monotone"
                dataKey={model.name}
                stroke={colors[i % colors.length]}
                strokeWidth={2}
                dot={{ r: 4 }}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
