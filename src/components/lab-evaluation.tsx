"use client";

import { useState } from "react";
import {
  isRerankingMethod,
  methods,
  type Method,
  type SearchResult,
} from "@/lib/types";
import { retrievalMetrics } from "@/lib/evaluation-metrics";
import { metricReferences } from "@/lib/evaluation-references";
import RagasEvaluationPanel, { type RagasReports } from "./ragas-evaluation";
import "./lab-evaluation.css";

export type LabComparison = {
  id: string;
  query: string;
  retrieval_query?: string;
  warning?: string;
  snapshot: string;
  api?: string;
  version?: string;
};
const labels: Record<Method, string> = {
  bm25: "BM25",
  semantic: "Embeddings",
  hybrid: "Híbrido",
  rerank: "Híbrida + LLM",
  cross_encoder: "Híbrida + Cross-Encoder",
};

export default function LabEvaluation({
  results,
  comparison,
  busy,
  annotator,
}: {
  results: Partial<Record<Method, SearchResult>>;
  comparison?: LabComparison;
  busy: boolean;
  annotator: string;
}) {
  const [judgments, setJudgments] = useState<Record<string, number>>({});
  const [ragas, setRagas] = useState<RagasReports>({});
  const sources = [
    ...new Map(
      methods
        .flatMap((method) => results[method]?.sources ?? [])
        .map((source) => [source.id, source]),
    ).values(),
  ].sort((a, b) => a.id.localeCompare(b.id));
  const remaining = sources.filter(
    (source) => judgments[source.id] === undefined,
  ).length;
  const relevantCount = Object.values(judgments).filter(
    (grade) => grade > 0,
  ).length;
  const sameSnapshot = Object.values(results).every(
    (result) => result.snapshot === comparison?.snapshot,
  );
  const reviewed =
    !busy && sources.length > 0 && remaining === 0 && sameSnapshot;
  const evaluated = reviewed && relevantCount > 0;
  const rows = methods.map((method) => {
    const result = results[method];
    const excluded =
      isRerankingMethod(method) && result && !result.rerank_applied;
    const metrics =
      evaluated && result
        ? retrievalMetrics(
            result.sources.map((source) => source.id),
            judgments,
          )
        : null;
    let status = "Evaluado";
    if (!result) {
      status = busy
        ? "Buscando"
        : comparison
          ? "Sin resultado"
          : "Sin consulta";
    } else if (excluded) {
      status = "Fallback híbrido (reranking no aplicado)";
    } else if (!sameSnapshot) {
      status = "Snapshot diferente";
    } else if (busy || remaining > 0) {
      status = "Pendiente de anotación";
    } else if (!relevantCount) {
      status = "Sin relevantes identificados";
    }
    return {
      method,
      status,
      metrics,
      rerank_applied: result?.rerank_applied ?? false,
      fallback: Boolean(excluded),
    };
  });

  function download() {
    if ((!reviewed && !Object.keys(ragas).length) || !comparison) return;
    const reviewedAt = new Date().toISOString();
    const report = {
      scope: "single_query_exploration",
      query: comparison.query,
      snapshot: comparison.snapshot,
      filters: { api: comparison.api, version: comparison.version },
      query_translation: Boolean(
        comparison.retrieval_query &&
        comparison.retrieval_query !== comparison.query,
      ),
      retrieval_query: comparison.retrieval_query,
      relevance: { 0: "irrelevant", 1: "partial", 2: "direct" },
      metric_policy: {
        positive_grade: ">0",
        failed_reranker: "hybrid_fallback_included",
        precision_at_5_denominator: 5,
        hit_rate_at_5:
          "1 if at least one relevant chunk occurs in top 5; 0 otherwise",
        map_at_10:
          "AP@10 for this query: sum of precision at relevant ranks through 10 divided by all known relevant chunks; MAP is its macro mean across answerable queries",
        no_known_relevant: "N/A; excluded from all six aggregate metrics",
      },
      recall_denominator:
        "known relevant passages in the judged pool; relevant passages outside the pool may be missing",
      judgments: sources
        .filter((source) => judgments[source.id] !== undefined)
        .map((source) => ({
          chunk_id: source.id,
          grade: judgments[source.id],
          annotator,
          reviewed_at: reviewedAt,
        })),
      sources,
      results,
      metrics: rows,
      conditional_reranker_metrics: rows
        .filter((row) => isRerankingMethod(row.method))
        .map((row) => ({ ...row, metrics: row.fallback ? null : row.metrics })),
      ragas,
      metric_references: metricReferences,
      evaluation_note:
        "Framework scores are not interchangeable. Both engines receive the same generated response and ordered contexts when evaluated together.",
    };
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = `camara-evaluacion-${reviewedAt.replaceAll(/[:.]/g, "-")}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <>
      <RagasEvaluationPanel
        results={results}
        comparison={comparison}
        busy={busy}
        reports={ragas}
        onChange={setRagas}
      />
      <section className="evaluation-panel" aria-labelledby="evaluation-title">
        <h2 id="evaluation-title">Métricas de recuperación</h2>
        <p>
          Precision@5 mide la proporción relevante entre cinco posiciones;
          Recall@5, la cobertura; Hit Rate@5, si aparece algún relevante. MRR@10
          mide la posición del primero; MAP@10 y nDCG@10 evalúan el orden. En
          las seis, un valor mayor es mejor.
        </p>
        <p className="evaluation-note">
          Las métricas del sistema incluyen el fallback híbrido cuando falla un
          reranker. La exportación separa además el análisis condicionado al
          reranking aplicado. Evaluación exploratoria de una consulta. MRR@10
          equivale aquí al rango recíproco de esta pregunta y MAP@10 muestra su
          AP@10. MRR y MAP son los promedios del conjunto de prueba.
        </p>
        {comparison && (
          <p className="evaluation-query">
            <strong>Consulta evaluada:</strong> {comparison.query}
            <br />
            <span>Snapshot: {comparison.snapshot}</span>
          </p>
        )}
        <div
          className="evaluation-table-wrapper"
          role="region"
          aria-label="Comparación de métricas de recuperación"
          tabIndex={0}
        >
          <table className="evaluation-table">
            <caption>
              Los mismos juicios humanos se aplican a los cinco métodos.
            </caption>
            <thead>
              <tr>
                <th scope="col">Método</th>
                <th scope="col">Precision@5</th>
                <th scope="col">Recall@5</th>
                <th scope="col">Hit Rate@5</th>
                <th scope="col">MRR@10</th>
                <th scope="col">MAP@10</th>
                <th scope="col">nDCG@10</th>
                <th scope="col">Estado</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.method}>
                  <th scope="row">{labels[row.method]}</th>
                  <td>
                    {row.metrics ? row.metrics.precision_at_5.toFixed(3) : "—"}
                  </td>
                  <td>
                    {row.metrics ? row.metrics.recall_at_5.toFixed(3) : "—"}
                  </td>
                  <td>
                    {row.metrics ? row.metrics.hit_rate_at_5.toFixed(3) : "—"}
                  </td>
                  <td>
                    {row.metrics ? row.metrics.mrr_at_10.toFixed(3) : "—"}
                  </td>
                  <td>
                    {row.metrics ? row.metrics.map_at_10.toFixed(3) : "—"}
                  </td>
                  <td>
                    {row.metrics ? row.metrics.ndcg_at_10.toFixed(3) : "—"}
                  </td>
                  <td>{row.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="evaluation-note">
          Recall y AP@10 usan el total de chunks relevantes conocidos del pool
          anotado. AP@10 suma la precisión en cada posición relevante hasta diez
          y divide por ese total. Precision@5 divide siempre por cinco, aunque
          haya menos resultados. El pool puede omitir evidencia: estos valores
          no son resultados finales. Sin relevantes identificados, las métricas
          quedan sin calcular; esto no confirma que la pregunta no tenga
          respuesta.
        </p>
        {!sources.length && (
          <p>
            Compará una pregunta y anotá los chunks recuperados para ver valores
            reales. No se asigna relevancia automáticamente.
          </p>
        )}
        {sources.length > 0 && !busy && (
          <>
            <p role="status">
              {remaining > 0
                ? `Faltan ${remaining} de ${sources.length} chunks por anotar.`
                : `${sources.length} chunks anotados; ${relevantCount} relevantes conocidos.`}
            </p>
            <details className="evaluation-judgments">
              <summary>
                Anotar relevancia de los chunks ({sources.length})
              </summary>
              <p>
                Revisá cada chunk: 0 irrelevante, 1 parcialmente relevante, 2
                directamente relevante. La lista reúne chunks únicos de todos
                los métodos y se presenta sin sus posiciones.
              </p>
              <ol role="list">
                {sources.map((source, index) => (
                  <li key={source.id}>
                    <strong>
                      {source.api} · {source.version}
                    </strong>
                    <p>{source.title}</p>
                    <details>
                      <summary>Leer chunk {index + 1}</summary>
                      <pre className="source-content">{source.content}</pre>
                    </details>
                    <label htmlFor={`passage-grade-${index}`}>
                      Relevancia del chunk {index + 1}
                    </label>
                    <select
                      id={`passage-grade-${index}`}
                      value={judgments[source.id] ?? ""}
                      onChange={(event) => {
                        const value = event.target.value;
                        setJudgments((previous) => {
                          const next = { ...previous };
                          if (value === "") delete next[source.id];
                          else next[source.id] = Number(value);
                          return next;
                        });
                      }}
                    >
                      <option value="">Sin revisar</option>
                      <option value="0">0 · Irrelevante</option>
                      <option value="1">1 · Parcial</option>
                      <option value="2">2 · Directamente relevante</option>
                    </select>
                  </li>
                ))}
              </ol>
            </details>
            <p className="evaluation-note">
              Las anotaciones se reinician al comparar otra pregunta, salir del
              laboratorio o recargar. Exportá para conservarlas. Precision,
              Recall, Hit Rate, MRR y MAP consideran relevantes los grados 1 y
              2; nDCG usa ganancias 2^grado − 1.
            </p>
          </>
        )}
        <button
          type="button"
          className="primary-button"
          disabled={busy || (!reviewed && !Object.keys(ragas).length)}
          onClick={download}
        >
          Exportar evaluación JSON
        </button>
      </section>
    </>
  );
}
