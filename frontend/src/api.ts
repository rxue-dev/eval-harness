import type {
  EvalSuite,
  EvalSuiteDetail,
  Model,
  EvalRun,
  EvalRunDetail,
  RunStatus,
  SuiteComparison,
  ModelHistory,
  RegressionReport,
} from './types'

const BASE = '/api'

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const opts: RequestInit = {
    method,
    headers: { 'Content-Type': 'application/json' },
  }
  if (body) opts.body = JSON.stringify(body)
  const res = await fetch(`${BASE}${path}`, opts)
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`)
  return res.json()
}

export const api = {
  suites: {
    list: () => request<EvalSuite[]>('GET', '/suites'),
    get: (id: number) => request<EvalSuiteDetail>('GET', `/suites/${id}`),
    create: (name: string, description: string) =>
      request<EvalSuite>('POST', '/suites', { name, description }),
    addPrompt: (suiteId: number, prompt_text: string, reference_output?: string, category?: string) =>
      request('POST', `/suites/${suiteId}/prompts`, { prompt_text, reference_output, category }),
  },
  models: {
    list: () => request<Model[]>('GET', '/models'),
    create: (name: string, provider: string, model_version?: string) =>
      request<Model>('POST', '/models', { name, provider, model_version }),
  },
  runs: {
    list: (params?: { suite_id?: number; model_id?: number }) => {
      const qs = new URLSearchParams()
      if (params?.suite_id) qs.set('suite_id', String(params.suite_id))
      if (params?.model_id) qs.set('model_id', String(params.model_id))
      const q = qs.toString()
      return request<EvalRun[]>('GET', `/runs${q ? '?' + q : ''}`)
    },
    get: (id: number) => request<EvalRunDetail>('GET', `/runs/${id}`),
    start: (suite_id: number, model_id: number, metrics: string[]) =>
      request<EvalRun>('POST', '/runs', { suite_id, model_id, metrics }),
    status: (id: number) => request<RunStatus>('GET', `/runs/${id}/status`),
  },
  comparisons: {
    bySuite: (suiteId: number) => request<SuiteComparison>('GET', `/comparisons/by-suite/${suiteId}`),
    byModel: (modelId: number) => request<ModelHistory>('GET', `/comparisons/by-model/${modelId}`),
  },
  regressions: {
    detect: () => request<RegressionReport>('POST', '/regressions/detect'),
  },
}
