import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { api } from '../api'
import type { EvalSuiteDetail, SuiteComparison } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'

export default function SuiteDetail() {
  const { id } = useParams<{ id: string }>()
  const [suite, setSuite] = useState<EvalSuiteDetail | null>(null)
  const [comparison, setComparison] = useState<SuiteComparison | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!id) return
    const suiteId = Number(id)
    Promise.all([
      api.suites.get(suiteId),
      api.comparisons.bySuite(suiteId),
    ]).then(([s, c]) => {
      setSuite(s)
      setComparison(c)
      setLoading(false)
    })
  }, [id])

  if (loading || !suite) return <LoadingSpinner />

  const chartData = comparison?.models.map(m => {
    const row: Record<string, unknown> = { model: m.model_name }
    m.metrics.forEach(metric => { row[metric.metric_name] = metric.avg_score })
    return row
  }) || []

  const metricNames = comparison?.models[0]?.metrics.map(m => m.metric_name) || []
  const colors = ['#6366f1', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6']

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold">{suite.name}</h1>
        <p className="text-gray-500 mt-1">{suite.description}</p>
        <p className="text-sm text-gray-400 mt-1">{suite.prompts.length} prompts</p>
      </div>

      {chartData.length > 0 && (
        <section>
          <h2 className="text-lg font-semibold mb-3">Model Comparison (Latest Runs)</h2>
          <div className="bg-white rounded-lg shadow p-4" style={{ height: 300 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="model" />
                <YAxis domain={[0, 1]} />
                <Tooltip />
                <Legend />
                {metricNames.map((name, i) => (
                  <Bar key={name} dataKey={name} fill={colors[i % colors.length]} />
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      <section>
        <h2 className="text-lg font-semibold mb-3">Test Prompts</h2>
        <div className="space-y-2">
          {suite.prompts.map(prompt => (
            <details key={prompt.id} className="bg-white rounded-lg shadow p-3">
              <summary className="cursor-pointer font-medium text-sm">
                {prompt.prompt_text.slice(0, 80)}...
              </summary>
              <div className="mt-2 text-sm space-y-1">
                <div><span className="text-gray-500">Full prompt:</span> {prompt.prompt_text}</div>
                {prompt.reference_output && (
                  <div><span className="text-gray-500">Reference:</span> {prompt.reference_output}</div>
                )}
                <div><span className="text-gray-500">Category:</span> {prompt.category}</div>
              </div>
            </details>
          ))}
        </div>
      </section>
    </div>
  )
}
