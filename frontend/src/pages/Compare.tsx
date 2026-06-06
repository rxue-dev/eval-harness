import { useEffect, useState } from 'react'
import { api } from '../api'
import type { EvalSuite, Model, SuiteComparison } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'

export default function Compare() {
  const [suites, setSuites] = useState<EvalSuite[]>([])
  const [models, setModels] = useState<Model[]>([])
  const [selectedSuite, setSelectedSuite] = useState<number | null>(null)
  const [selectedModels, setSelectedModels] = useState<number[]>([])
  const [comparison, setComparison] = useState<SuiteComparison | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([api.suites.list(), api.models.list()]).then(([s, m]) => {
      setSuites(s)
      setModels(m)
      setLoading(false)
      if (s.length > 0) setSelectedSuite(s[0].id)
      setSelectedModels(m.map(mo => mo.id))
    })
  }, [])

  useEffect(() => {
    if (!selectedSuite) return
    api.comparisons.bySuite(selectedSuite).then(setComparison)
  }, [selectedSuite])

  if (loading) return <LoadingSpinner />

  const filteredModels = comparison?.models.filter(m => selectedModels.includes(m.model_id)) || []

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Model Comparison</h1>

      <div className="flex gap-4 items-end flex-wrap">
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
          <label className="text-sm text-gray-500 block mb-1">Models</label>
          <div className="flex gap-2">
            {models.map(m => (
              <label key={m.id} className="flex items-center gap-1 text-sm">
                <input
                  type="checkbox"
                  checked={selectedModels.includes(m.id)}
                  onChange={e => {
                    if (e.target.checked) setSelectedModels([...selectedModels, m.id])
                    else setSelectedModels(selectedModels.filter(id => id !== m.id))
                  }}
                />
                {m.name}
              </label>
            ))}
          </div>
        </div>
      </div>

      {filteredModels.length > 0 && (
        <div className="bg-white rounded-lg shadow overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-left">
              <tr>
                <th className="px-4 py-2">Model</th>
                {filteredModels[0]?.metrics.map(m => (
                  <th key={m.metric_name} className="px-4 py-2">{m.metric_name}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filteredModels.map(m => (
                <tr key={m.model_id} className="border-t">
                  <td className="px-4 py-2 font-medium">{m.model_name}</td>
                  {m.metrics.map(metric => {
                    const best = Math.max(
                      ...filteredModels.map(fm =>
                        fm.metrics.find(mm => mm.metric_name === metric.metric_name)?.avg_score || 0
                      )
                    )
                    const isBest = metric.avg_score === best && filteredModels.length > 1
                    return (
                      <td
                        key={metric.metric_name}
                        className={`px-4 py-2 ${isBest ? 'bg-green-50 font-semibold text-green-700' : ''}`}
                      >
                        {metric.avg_score.toFixed(3)}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
