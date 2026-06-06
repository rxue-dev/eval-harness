import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { EvalRun, EvalSuite, Model, Regression } from '../types'
import StatusBadge from '../components/StatusBadge'
import LoadingSpinner from '../components/LoadingSpinner'

export default function Dashboard() {
  const [suites, setSuites] = useState<EvalSuite[]>([])
  const [models, setModels] = useState<Model[]>([])
  const [runs, setRuns] = useState<EvalRun[]>([])
  const [regressions, setRegressions] = useState<Regression[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      api.suites.list(),
      api.models.list(),
      api.runs.list(),
      api.regressions.detect(),
    ]).then(([s, m, r, reg]) => {
      setSuites(s)
      setModels(m)
      setRuns(r)
      setRegressions(reg.regressions)
      setLoading(false)
    })
  }, [])

  if (loading) return <LoadingSpinner />

  const recentRuns = runs.slice(0, 10)

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-bold">Dashboard</h1>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card label="Total Suites" value={suites.length} />
        <Card label="Total Models" value={models.length} />
        <Card label="Total Runs" value={runs.length} />
        <Card label="Regressions" value={regressions.length} color={regressions.length > 0 ? 'red' : 'green'} />
      </div>

      <section>
        <h2 className="text-lg font-semibold mb-3">Recent Runs</h2>
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-left">
              <tr>
                <th className="px-4 py-2">ID</th>
                <th className="px-4 py-2">Suite</th>
                <th className="px-4 py-2">Model</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2">Started</th>
              </tr>
            </thead>
            <tbody>
              {recentRuns.map(run => (
                <tr key={run.id} className="border-t hover:bg-gray-50">
                  <td className="px-4 py-2">
                    <Link to={`/runs/${run.id}`} className="text-indigo-600 hover:underline">
                      #{run.id}
                    </Link>
                  </td>
                  <td className="px-4 py-2">{suites.find(s => s.id === run.suite_id)?.name || run.suite_id}</td>
                  <td className="px-4 py-2">{models.find(m => m.id === run.model_id)?.name || run.model_id}</td>
                  <td className="px-4 py-2"><StatusBadge status={run.status} /></td>
                  <td className="px-4 py-2">{new Date(run.started_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {regressions.length > 0 && (
        <section>
          <h2 className="text-lg font-semibold mb-3 text-red-700">Regressions Detected</h2>
          <div className="bg-white rounded-lg shadow overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-red-50 text-left">
                <tr>
                  <th className="px-4 py-2">Model</th>
                  <th className="px-4 py-2">Suite</th>
                  <th className="px-4 py-2">Metric</th>
                  <th className="px-4 py-2">Delta</th>
                </tr>
              </thead>
              <tbody>
                {regressions.map((r, i) => (
                  <tr key={i} className="border-t">
                    <td className="px-4 py-2">{r.model_name}</td>
                    <td className="px-4 py-2">{r.suite_name}</td>
                    <td className="px-4 py-2">{r.metric_name}</td>
                    <td className="px-4 py-2 text-red-600 font-medium">{r.delta.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}

function Card({ label, value, color = 'indigo' }: { label: string; value: number; color?: string }) {
  const colorMap: Record<string, string> = {
    indigo: 'text-indigo-600',
    red: 'text-red-600',
    green: 'text-green-600',
  }
  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="text-sm text-gray-500">{label}</div>
      <div className={`text-2xl font-bold ${colorMap[color] || 'text-indigo-600'}`}>{value}</div>
    </div>
  )
}
