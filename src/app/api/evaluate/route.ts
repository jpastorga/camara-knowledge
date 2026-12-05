import { z } from "zod";
import {
  authenticated,
  checkOrigin,
  failure,
  HttpError,
  reserveQuery,
} from "@/lib/http";
import { required } from "@/lib/env";
import { resolveSnapshot } from "@/lib/retrieval";
import { generateAnswer } from "@/lib/providers";
import { CitationFilter } from "@/lib/stream";
import { rerankDocument } from "@/lib/ranking";
import { isRerankingMethod, methods, type Source } from "@/lib/types";
import { logRag, ragFetch, withRagTrace } from "@/lib/rag-logging";
import {
  evaluationEngines,
  deepevalMetricNames,
  ragasMetricNames,
  type RagasEvaluation,
  type EngineEvaluation,
} from "@/lib/ragas-types";

export const maxDuration = 300;
const inputSchema = z.object({
  query: z.string().trim().min(1).max(2000),
  method: z.enum(methods),
  snapshot: z.uuid(),
  sources: z
    .array(z.object({ id: z.uuid() }))
    .max(10)
    .refine(
      (sources) =>
        new Set(sources.map((source) => source.id)).size === sources.length,
    ),
  rerank_applied: z.boolean(),
  evaluators: z
    .array(z.enum(evaluationEngines))
    .min(1)
    .max(2)
    .refine((values) => new Set(values).size === values.length)
    .default(["ragas"]),
});
const deepEvalScoreSchema = z.object({
  metrics: z.object({
    faithfulness: z.number().min(0).max(1).nullable(),
    answer_relevancy: z.number().min(0).max(1).nullable(),
    contextual_relevancy: z.number().min(0).max(1).nullable(),
  }),
  reasons: z.record(z.string(), z.string()),
  errors: z.record(z.string(), z.string()),
  evaluator_model: z.string(),
  deepeval_version: z.string(),
  evaluated_at: z.iso.datetime(),
});
const scoreSchema = z.object({
  metrics: z.object({
    faithfulness: z.number().min(0).max(1).nullable(),
    answer_relevancy: z.number().min(-1).max(1).nullable(),
    context_utilization: z.number().min(0).max(1).nullable(),
  }),
  errors: z.record(z.string(), z.string()),
  evaluator_model: z.string(),
  embedding_model: z.string(),
  ragas_version: z.string(),
  evaluated_at: z.iso.datetime(),
});
const noMetrics = {
  faithfulness: null,
  answer_relevancy: null,
  context_utilization: null,
};

export async function POST(request: Request) {
  return withRagTrace(request, () => handleEvaluation(request));
}
async function handleEvaluation(request: Request) {
  try {
    checkOrigin(request);
    const { db } = await authenticated();
    const input = inputSchema.parse(await request.json());
    logRag(
      "evaluation.input",
      {
        method: input.method,
        snapshot: input.snapshot,
        source_count: input.sources.length,
        evaluators: input.evaluators,
      },
      { input },
    );
    const report: RagasEvaluation = {
      method: input.method,
      snapshot: input.snapshot,
      response: "",
      status: "excluded",
      metrics: { ...noMetrics },
      errors: {},
      generation_model: process.env.OPENCODE_MODEL ?? "gpt-6-luna",
      evaluated_at: new Date().toISOString(),
      usage: {},
      evaluators: input.evaluators,
      evaluations: {},
    };
    const reply = () => {
      logRag(
        "evaluation.result",
        { status: report.status, method: report.method },
        { report },
      );
      return Response.json(report, {
        headers: { "Cache-Control": "private, no-store" },
      });
    };
    if (
      !input.sources.length ||
      (isRerankingMethod(input.method) && !input.rerank_applied)
    ) {
      report.errors.excluded = input.sources.length
        ? "Reranking no aplicado."
        : "Sin pasajes recuperados.";
      return reply();
    }
    // Rehydrate only this snapshot's evidence, preserving the submitted ranking.
    // Client-supplied document content is never sent to either model.
    await resolveSnapshot(db, input.snapshot);
    const ids = input.sources.map((source) => source.id);
    const { data, error } = await db
      .from("ck_chunks")
      .select("id,api,version,title,content,source_url")
      .eq("snapshot_id", input.snapshot)
      .in("id", ids);
    if (error) throw error;
    const found = new Map<string, Source>(
      (data ?? []).map((source) => [source.id, { ...source, score: 0 }]),
    );
    if (found.size !== ids.length)
      throw new HttpError(
        400,
        "Los pasajes no pertenecen al snapshot seleccionado.",
      );
    const sources = ids.map((id) => found.get(id)!);
    const contexts = sources.map(rerankDocument);
    report.retrieved_contexts = contexts;
    if (
      contexts.some((context) => context.length > 50000) ||
      contexts.join("").length > 200000
    )
      throw new HttpError(
        400,
        "Los pasajes superan el tamaño admitido por la evaluación.",
      );
    const base = process.env.RAGAS_SERVICE_URL;
    const token = process.env.RAGAS_SERVICE_TOKEN;
    if (!base || !token)
      throw new HttpError(
        503,
        "El servicio de evaluación no está configurado. Iniciá ambos servicios con npm run dev:local.",
      );
    const headers = {
      "Content-Type": "application/json",
      Authorization: `Bearer ${required("RAGAS_SERVICE_TOKEN")}`,
    };
    try {
      const health = await ragFetch(
        "evaluation_health",
        `${base.replace(/\/$/, "")}/health`,
        {
          headers,
          signal: AbortSignal.any([request.signal, AbortSignal.timeout(5000)]),
          cache: "no-store",
        },
      );
      if (!health.ok) throw new Error("health failed");
      const availability = await health.json();
      if (!availability.configured)
        throw new HttpError(
          503,
          "Configurá OPENAI_API_KEY y RAGAS_SERVICE_TOKEN para evaluar con RAGAS y DeepEval.",
        );
      const available = availability.evaluators ?? ["ragas"];
      if (input.evaluators.some((engine) => !available.includes(engine)))
        throw new HttpError(
          503,
          "Falta un evaluador seleccionado. Instalá requirements-ragas.txt y reiniciá npm run dev:local.",
        );
    } catch (error) {
      if (error instanceof HttpError) throw error;
      throw new HttpError(
        503,
        "No se pudo conectar con el servicio de evaluación. Iniciá ambos servicios con npm run dev:local.",
      );
    }
    await reserveQuery(db);
    const filter = new CitationFilter(sources.length);
    for await (const event of generateAnswer(
      input.query,
      sources,
      [],
      request.signal,
    )) {
      if (event.type === "delta") report.response += filter.push(event.text);
      else report.usage.generation = event.usage;
    }
    report.response += filter.finish();
    if (!report.response.trim())
      throw new HttpError(503, "El generador devolvió una respuesta vacía.");
    await Promise.all(
      input.evaluators.map(async (engine) => {
        const names =
          engine === "ragas" ? ragasMetricNames : deepevalMetricNames;
        let result: EngineEvaluation = {
          status: "error",
          metrics: Object.fromEntries(names.map((name) => [name, null])),
          errors: {},
        };
        try {
          const response = await ragFetch(
            engine,
            `${base.replace(/\/$/, "")}/evaluate`,
            {
              method: "POST",
              headers,
              body: JSON.stringify({
                user_input: input.query,
                response: report.response,
                retrieved_contexts: contexts,
                framework: engine,
              }),
              signal: AbortSignal.any([
                request.signal,
                AbortSignal.timeout(190000),
              ]),
              cache: "no-store",
            },
          );
          if (!response.ok) throw new Error("Evaluation request failed");
          const payload = await response.json();
          const scored =
            engine === "ragas"
              ? scoreSchema.parse(payload)
              : deepEvalScoreSchema.parse(payload);
          if (engine === "ragas") Object.assign(report, scored);
          const completed = Object.values(scored.metrics).filter(
            (value) => value !== null,
          ).length;
          result = {
            ...scored,
            status:
              completed === names.length
                ? "evaluated"
                : completed
                  ? "partial"
                  : "error",
          };
        } catch (error) {
          logRag("evaluation.error", { engine, error });
          result.errors.service = `No se pudo completar ${engine === "ragas" ? "RAGAS" : "DeepEval"}. La respuesta generada se conserva; revisá el servicio Python y la configuración de OpenAI.`;
          if (engine === "ragas") report.errors = result.errors;
        }
        report.evaluations![engine] = result;
      }),
    );
    const evaluated = Object.values(report.evaluations!);
    report.status = evaluated.every((result) => result.status === "evaluated")
      ? "evaluated"
      : evaluated.some((result) =>
            Object.values(result.metrics).some((value) => value !== null),
          )
        ? "partial"
        : "error";
    return reply();
  } catch (error) {
    logRag("evaluation.error", { error });
    return failure(error);
  }
}
