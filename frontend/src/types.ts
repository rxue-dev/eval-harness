export interface EvalSuite {
  id: number
  name: string
  description: string
  created_at: string
}

export interface TestPrompt {
  id: number
  suite_id: number
  prompt_text: string
  reference_output: string | null
  category: string
  created_at: string
}

export interface EvalSuiteDetail extends EvalSuite {
  prompts: TestPrompt[]
}

export interface Model {
  id: number
  name: string
  provider: string
  model_version: string
  created_at: string
}

export interface MetricScore {
  id: number
  metric_name: string
  score: number
  details: Record<string, unknown> | null
}

export interface RunResult {
  id: number
  prompt_id: number
  model_output: string
  latency_ms: number
  tokens_used: number
  scores: MetricScore[]
  prompt: TestPrompt | null
}

export interface EvalRun {
  id: number
  suite_id: number
  model_id: number
  started_at: string
  completed_at: string | null
  status: string
  notes: string
  metrics_requested: string[] | null
}

export interface EvalRunDetail extends EvalRun {
  results: RunResult[]
  suite: EvalSuite | null
  model: Model | null
}

export interface RunStatus {
  id: number
  status: string
  progress: number
  completed_prompts: number
  total_prompts: number
}

export interface MetricAggregate {
  metric_name: string
  avg_score: number
  count: number
}

export interface ModelOnSuiteAggregate {
  model_id: number
  model_name: string
  run_id: number
  started_at: string
  metrics: MetricAggregate[]
}

export interface SuiteComparison {
  suite_id: number
  suite_name: string
  models: ModelOnSuiteAggregate[]
}

export interface TrendPoint {
  run_id: number
  started_at: string
  metric_name: string
  avg_score: number
}

export interface ModelTrend {
  model_id: number
  model_name: string
  suite_id: number
  suite_name: string
  points: TrendPoint[]
}

export interface ModelHistory {
  model_id: number
  model_name: string
  trends: ModelTrend[]
}

export interface Regression {
  model_id: number
  model_name: string
  suite_id: number
  suite_name: string
  metric_name: string
  previous_score: number
  current_score: number
  delta: number
  previous_run_id: number
  current_run_id: number
}

export interface RegressionReport {
  threshold: number
  regressions: Regression[]
}
