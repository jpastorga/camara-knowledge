"use client";

import { useEffect, useRef, useState } from "react";
import {
  isRerankingMethod,
  methods,
  type Method,
  type SearchResult,
} from "@/lib/types";
import {
  evaluationEngines,
  type EvaluationEngine,
  type EngineEvaluation,
  type RagasEvaluation,
} from "@/lib/ragas-types";
import { metricReferences } from "@/lib/evaluation-references";
import type { LabComparison } from "./lab-evaluation";

export type RagasReports = Partial<Record<Method, RagasEvaluation>>;
const labels: Record<Method, string> = {
  bm25: "BM25",
  semantic: "Embeddings",
  hybrid: "Híbrido",
  rerank: "Híbrida + LLM",
  cross_encoder: "Híbrida + Cross-Encoder",
};
const statuses = {
  evaluated: "Evaluado",
  partial: "Evaluación parcial",
  error: "Error de evaluación",
  excluded: "Excluido",
};
const engineLabels = { ragas: "RAGAS", deepeval: "DeepEval" };
function engineResult(
  report: RagasEvaluation | undefined,
  engine: EvaluationEngine,
): EngineEvaluation | undefined {
  if (!report || report.status === "excluded") return;
  if (report.evaluations) return report.evaluations[engine];
  // Earlier RAGAS exports and responses have no evaluations envelope.
  if (engine === "ragas") return { ...report, status: report.status };
}

export default function RagasEvaluationPanel({
  results,
  comparison,
  busy,
  reports,
  onChange,
}: {
  results: Partial<Record<Method, SearchResult>>;
  comparison?: LabComparison;
  busy: boolean;
  reports: RagasReports;
  onChange: (reports: RagasReports) => void;
}) {
  const [running, setRunning] = useState(false);
  const [current, setCurrent] = useState<Method>();
  const [selected, setSelected] = useState<EvaluationEngine[]>(["ragas"]);
  const selectedLabel = selected
    .map((engine) => engineLabels[engine])
    .join(" y ");
  const completed = Object.keys(reports).length;
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  const eligible = methods.filter((method) => {
    const result = results[method];
    return (
      result?.snapshot === comparison?.snapshot &&
      result?.sources.length &&
      (!isRerankingMethod(method) || result.rerank_applied)
    );
  });

  async function evaluate(evaluators: EvaluationEngine[]) {
    if (
      running ||
      busy ||
      !comparison ||
      !eligible.length ||
      controller.current
    )
      return;
    const pending = new AbortController();
    controller.current = pending;
    setRunning(true);
    setSelected(evaluators);
    const next: RagasReports = {};
    onChange({});
    try {
      for (const method of eligible) {
        if (pending.signal.aborted) break;
        setCurrent(method);
        try {
          const response = await fetch("/api/evaluate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              query: comparison.query,
              ...results[method],
              evaluators,
            }),
            signal: AbortSignal.any([
              pending.signal,
              AbortSignal.timeout(300000),
            ]),
          });
          const report = await response.json();
          if (!response.ok)
            throw new Error(report.error ?? "No se pudo evaluar este método.");
          next[method] = report;
        } catch (error) {
          if (pending.signal.aborted) break;
          const message =
            error instanceof Error
              ? error.message
              : "No se pudo evaluar este método.";
          next[method] = {
            method,
            snapshot: comparison.snapshot,
            status: "error",
            response: "",
            metrics: {
              faithfulness: null,
              answer_relevancy: null,
              context_utilization: null,
            },
            errors: {
              request: message,
            },
            generation_model: "",
            evaluated_at: new Date().toISOString(),
            usage: {},
            evaluators,
            evaluations: Object.fromEntries(
              evaluators.map((engine) => [
                engine,
                {
                  status: "error",
                  metrics: {},
                  errors: {
                    request: message,
                  },
                },
              ]),
            ),
          };
        }
        if (pending.signal.aborted) break;
        onChange({ ...next });
      }
    } finally {
      if (!pending.signal.aborted) {
        setRunning(false);
        setCurrent(undefined);
      }
      if (controller.current === pending) controller.current = null;
    }
  }

  function statusFor(method: Method, engine: EvaluationEngine) {
    if (current === method && running) return "Evaluando";
    const report = reports[method];
    if (report?.status === "excluded") return statuses.excluded;
    const scored = engineResult(report, engine);
    if (scored) return statuses[scored.status];
    if (report) return "No seleccionado";
    const result = results[method];
    if (!result) return "Sin resultado";
    if (result.snapshot !== comparison?.snapshot) return "Snapshot diferente";
    if (isRerankingMethod(method) && !result.rerank_applied)
      return "Excluido: reranking no aplicado";
    if (!result.sources.length) return "Excluido: sin pasajes";
    return "Sin evaluar";
  }

  return (
    <section className="evaluation-panel" aria-labelledby="ragas-title">
      <h2 id="ragas-title">Evaluación automática con RAGAS y DeepEval</h2>
      <p>
        Genera una respuesta por método con los pasajes recuperados y la evalúa
        con RAGAS, DeepEval o ambos sobre la misma respuesta y el mismo
        contexto. No requiere anotaciones ni una respuesta ideal.
      </p>
      <p className="evaluation-note" id="ragas-cost">
        Son estimaciones automáticas, no juicios humanos. Los puntajes de ambos
        motores no son equivalentes, incluso cuando sus métricas comparten
        nombre. Cada método consume una consulta adicional de tu cuota y
        llamadas de pago a los proveedores. Los resultados se reinician al
        comparar o salir.
      </p>
      <div className="evaluation-actions">
        <button
          type="button"
          className="primary-button"
          onClick={() => evaluate(["ragas", "deepeval"])}
          disabled={busy || running || !eligible.length}
          aria-describedby="ragas-cost"
        >
          {running ? `Evaluando con ${selectedLabel}…` : "Evaluar con ambos"}
        </button>
        {evaluationEngines.map((engine) => (
          <button
            key={engine}
            type="button"
            className="primary-button"
            onClick={() => evaluate([engine])}
            disabled={busy || running || !eligible.length}
            aria-describedby="ragas-cost"
          >
            Evaluar con {engineLabels[engine]}
          </button>
        ))}
      </div>
      {running && (
        <p>
          Evaluando {current ? labels[current] : "métodos"}: {completed} de{" "}
          {eligible.length} completados.
          <progress
            max={eligible.length}
            value={completed}
            aria-label={`Métodos evaluados con ${selectedLabel}`}
          />
        </p>
      )}
      <p role="status">
        {!running && completed > 0
          ? `Evaluación ${selectedLabel} finalizada: ${completed} métodos procesados. Revisá sus estados.`
          : ""}
      </p>
      {evaluationEngines.map((engine) => (
        <section key={engine} aria-labelledby={`${engine}-metrics-title`}>
          <h3 id={`${engine}-metrics-title`}>{engineLabels[engine]}</h3>
          <div
            className="evaluation-table-wrapper"
            role="region"
            aria-label={`Métricas ${engineLabels[engine]} por método`}
            tabIndex={0}
          >
            <table className="evaluation-table">
              <caption>
                Resultados de la consulta actual; un valor ausente no equivale a
                cero.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Método</th>
                  {metricReferences[engine].map((metric) => (
                    <th scope="col" key={metric.id}>
                      <a href={metric.url} target="_blank" rel="noreferrer">
                        {metric.name}
                      </a>
                    </th>
                  ))}
                  <th scope="col">Estado</th>
                </tr>
              </thead>
              <tbody>
                {methods.map((method) => {
                  const report = engineResult(reports[method], engine);
                  return (
                    <tr key={method}>
                      <th scope="row">{labels[method]}</th>
                      {metricReferences[engine].map(({ id: name }) => (
                        <td key={name}>
                          {report?.metrics[name] != null
                            ? report.metrics[name]!.toFixed(3)
                            : "—"}
                        </td>
                      ))}
                      <td>{statusFor(method, engine)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <details className="evaluation-references">
            <summary>
              Definiciones y referencias de {engineLabels[engine]}
            </summary>
            <dl>
              {metricReferences[engine].map((metric) => (
                <div key={metric.id}>
                  <dt>
                    <a href={metric.url} target="_blank" rel="noreferrer">
                      {metric.name}
                    </a>{" "}
                    · {metric.range} · mayor es mejor
                  </dt>
                  <dd>{metric.description}</dd>
                </div>
              ))}
            </dl>
          </details>
          {methods.map((method) => {
            const scored = engineResult(reports[method], engine);
            if (!scored) return null;
            return (
              <div key={method} className="ragas-answer">
                <h4>
                  {labels[method]} · {engineLabels[engine]}
                </h4>
                {Object.entries(scored.errors).map(([metric, message]) => (
                  <p className="notice error" key={metric}>
                    {metric}: {message}
                  </p>
                ))}
                {scored.reasons && Object.keys(scored.reasons).length > 0 && (
                  <details>
                    <summary>
                      Ver explicaciones del evaluador para {labels[method]}
                    </summary>
                    {Object.entries(scored.reasons).map(([metric, reason]) => (
                      <p key={metric}>
                        <strong>
                          {metricReferences[engine].find(
                            (reference) => reference.id === metric,
                          )?.name ?? metric}
                          :
                        </strong>{" "}
                        {reason}
                      </p>
                    ))}
                  </details>
                )}
                {scored.evaluator_model && (
                  <p className="evaluation-note">
                    Evaluador: {scored.evaluator_model} · {engineLabels[engine]}{" "}
                    {scored.ragas_version ?? scored.deepeval_version}
                    {scored.embedding_model && (
                      <> · Embeddings: {scored.embedding_model}</>
                    )}
                  </p>
                )}
              </div>
            );
          })}
        </section>
      ))}
      <p className="evaluation-note">
        Contextual Recall y Contextual Precision de DeepEval requieren una
        respuesta ideal revisada; no se calculan en este laboratorio. Las
        métricas automáticas no reemplazan Recall@5, MRR y nDCG con juicios
        humanos.
      </p>
      {methods.map((method) => {
        const report = reports[method];
        if (!report) return null;
        return (
          <div key={method} className="ragas-answer">
            <h3>Respuesta de {labels[method]}</h3>
            {report.response && (
              <details>
                <summary>Ver respuesta evaluada</summary>
                <p className="ragas-response">{report.response}</p>
              </details>
            )}
          </div>
        );
      })}
    </section>
  );
}
