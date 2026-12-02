export const ragasMetricNames = [
  "faithfulness",
  "answer_relevancy",
  "context_utilization",
] as const;
export type RagasMetric = (typeof ragasMetricNames)[number];
export const evaluationEngines = ["ragas", "deepeval"] as const;
export type EvaluationEngine = (typeof evaluationEngines)[number];
export const deepevalMetricNames = [
  "faithfulness",
  "answer_relevancy",
  "contextual_relevancy",
] as const;
export type EngineEvaluation = {
  status: "evaluated" | "partial" | "error";
  metrics: Record<string, number | null>;
  errors: Record<string, string>;
  reasons?: Record<string, string>;
  evaluator_model?: string;
  embedding_model?: string;
  ragas_version?: string;
  deepeval_version?: string;
  evaluated_at?: string;
};
export type RagasEvaluation = {
  method: import("./types").Method;
  snapshot: string;
  status: "evaluated" | "partial" | "error" | "excluded";
  response: string;
  metrics: Record<RagasMetric, number | null>;
  errors: Record<string, string>;
  generation_model: string;
  evaluator_model?: string;
  embedding_model?: string;
  ragas_version?: string;
  evaluated_at: string;
  usage: Record<string, unknown>;
  evaluators?: EvaluationEngine[];
  evaluations?: Partial<Record<EvaluationEngine, EngineEvaluation>>;
  retrieved_contexts?: string[];
};
