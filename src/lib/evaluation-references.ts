import type { EvaluationEngine } from "./ragas-types";

export type MetricReference = {
  id: string;
  name: string;
  description: string;
  range: string;
  url: string;
};

export const metricReferences: Record<EvaluationEngine, MetricReference[]> = {
  ragas: [
    {
      id: "faithfulness",
      name: "Faithfulness",
      range: "0–1",
      description:
        "Proporción de afirmaciones de la respuesta respaldadas por los pasajes recuperados, según el modelo juez.",
      url: "https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/",
    },
    {
      id: "answer_relevancy",
      name: "Answer Relevancy",
      range: "−1–1",
      description:
        "Similitud coseno media entre la pregunta original y preguntas generadas a partir de la respuesta. Usa un LLM y embeddings; penaliza respuestas evasivas.",
      url: "https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/answer_relevance/",
    },
    {
      id: "context_utilization",
      name: "Context Utilization",
      range: "0–1",
      description:
        "Precisión promedio del ranking de pasajes útiles tomando como referencia la respuesta generada. Favorece los pasajes útiles en las primeras posiciones; no mide cobertura de una respuesta ideal.",
      url: "https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/context_precision/#context-utilization",
    },
  ],
  deepeval: [
    {
      id: "faithfulness",
      name: "Faithfulness",
      range: "0–1",
      description:
        "Proporción de afirmaciones de la respuesta que no contradicen la evidencia recuperada, según los veredictos del modelo juez.",
      url: "https://deepeval.com/docs/metrics-faithfulness",
    },
    {
      id: "answer_relevancy",
      name: "Answer Relevancy",
      range: "0–1",
      description:
        "Proporción de afirmaciones de la respuesta consideradas pertinentes a la pregunta por el modelo juez. No utiliza la comparación de embeddings de RAGAS.",
      url: "https://deepeval.com/docs/metrics-answer-relevancy",
    },
    {
      id: "contextual_relevancy",
      name: "Contextual Relevancy",
      range: "0–1",
      description:
        "Proporción de enunciados del contexto recuperado pertinentes a la pregunta. Mide ruido en el contexto; es distinta de Context Utilization de RAGAS.",
      url: "https://deepeval.com/docs/metrics-contextual-relevancy",
    },
  ],
};
