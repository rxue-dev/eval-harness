import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { EvalSuite } from '../types'
import LoadingSpinner from '../components/LoadingSpinner'

export default function Suites() {
  const [suites, setSuites] = useState<EvalSuite[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.suites.list().then(data => { setSuites(data); setLoading(false) })
  }, [])

  if (loading) return <LoadingSpinner />

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Eval Suites</h1>
      <div className="grid gap-4">
        {suites.map(suite => (
          <Link
            key={suite.id}
            to={`/suites/${suite.id}`}
            className="bg-white rounded-lg shadow p-4 hover:ring-2 hover:ring-indigo-200 transition"
          >
            <div className="font-semibold text-indigo-700">{suite.name}</div>
            <div className="text-sm text-gray-500 mt-1">{suite.description}</div>
          </Link>
        ))}
      </div>
    </div>
  )
}
