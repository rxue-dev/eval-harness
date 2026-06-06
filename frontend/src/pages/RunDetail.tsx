import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api'
import type { EvalRunDetail } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'
import StatusBadge from '../components/StatusBadge'

export default function RunDetail() {
  const { id } = useParams<{ id: string }>()
  const [run, setRun] = useState<EvalRunDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [expandedRow, setExpandedRow] = useState<number | null>(null)

  useEffect(() => {
    if (!id) return
    api.runs.get(Number(id)).then(data => { setRun(data); setLoading(false) })
  }, [id])

  if (loading || !run) return <LoadingSpinner />

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <h1 className="text-2xl font-bold">Run #{run.id}</h1>
        <StatusBadge status={run.status} />
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
        <div className="bg-white rounded shadow p-3">
          <div className="text-gray-500">Suite</div>
          <div className="font-medium">{run.suite?.name || run.suite_id}</div>
        </div>
        <div className="bg-white rounded shadow p-3">
          <div className="text-gray-500">Model</div>
          <div className="font-medium">{run.model?.name || run.model_id}</div>
        </div>
        <div className="bg-white rounded shadow p-3">
          <div className="text-gray-500">Started</div>
          <div className="font-medium">{new Date(run.started_at).toLocaleString()}</div>
        </div>
        <div className="bg-white rounded shadow p-3">
          <div className="text-gray-500">Completed</div>
          <div className="font-medium">{run.completed_at ? new Date(run.completed_at).toLocaleString() : '—'}</div>
        </div>
      </div>

      <div className="bg-white rounded-lg shadow overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 text-left">
            <tr>
              <th className="px-4 py-2">Prompt</th>
              <th className="px-4 py-2">Output</th>
              <th className="px-4 py-2">Latency</th>
              {run.metrics_requested?.map(m => (
                <th key={m} className="px-4 py-2">{m}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {run.results.map(result => (
              <tr
                key={result.id}
                className={`border-t hover:bg-gray-50 cursor-pointer ${expandedRow === result.id ? 'bg-indigo-50' : ''}`}
                onClick={() => setExpandedRow(expandedRow === result.id ? null : result.id)}
              >
                <td className="px-4 py-2 max-w-[200px] truncate">
                  {result.prompt?.prompt_text?.slice(0, 50) || '—'}
                </td>
                <td className="px-4 py-2 max-w-[200px] truncate">{result.model_output.slice(0, 50)}</td>
                <td className="px-4 py-2">{result.latency_ms}ms</td>
                {run.metrics_requested?.map(m => {
                  const s = result.scores.find(sc => sc.metric_name === m)
                  return <td key={m} className="px-4 py-2">{s ? s.score.toFixed(3) : '—'}</td>
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {expandedRow !== null && (() => {
        const result = run.results.find(r => r.id === expandedRow)
        if (!result) return null
        return (
          <div className="bg-white rounded-lg shadow p-4 space-y-3 text-sm">
            <h3 className="font-semibold">Detail View</h3>
            <div>
              <div className="text-gray-500 font-medium">Full Prompt</div>
              <div className="mt-1 bg-gray-50 p-2 rounded whitespace-pre-wrap">{result.prompt?.prompt_text}</div>
            </div>
            <div>
              <div className="text-gray-500 font-medium">Model Output</div>
              <div className="mt-1 bg-gray-50 p-2 rounded whitespace-pre-wrap">{result.model_output}</div>
            </div>
            {result.prompt?.reference_output && (
              <div>
                <div className="text-gray-500 font-medium">Reference Output</div>
                <div className="mt-1 bg-gray-50 p-2 rounded whitespace-pre-wrap">{result.prompt.reference_output}</div>
              </div>
            )}
            <div>
              <div className="text-gray-500 font-medium">Metric Scores</div>
              <div className="mt-1 space-y-1">
                {result.scores.map(s => (
                  <div key={s.id} className="flex gap-4">
                    <span className="font-medium w-32">{s.metric_name}</span>
                    <span>{s.score.toFixed(4)}</span>
                    {s.details && <span className="text-gray-400 text-xs">{JSON.stringify(s.details)}</span>}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )
      })()}
    </div>
  )
}
