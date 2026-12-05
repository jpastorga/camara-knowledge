import { ArrowRight, FlaskConical } from "lucide-react";
import { methods } from "@/lib/types";
import { labels } from "./types";
import { Sources, Timing } from "./source-evidence";
import LabEvaluation from "../lab-evaluation";
import type { WorkspaceModel } from "./model";
type Props = Pick<
  WorkspaceModel,
  | "busy"
  | "catalogLoading"
  | "compare"
  | "email"
  | "hasCorpus"
  | "labComparison"
  | "labErrors"
  | "labQuery"
  | "labResults"
  | "setLabQuery"
>;
export function LabView({
  busy,
  catalogLoading,
  compare,
  email,
  hasCorpus,
  labComparison,
  labErrors,
  labQuery,
  labResults,
  setLabQuery,
}: Props) {
  return (
    <section className="lab-view">
      <div className="lab-intro">
        <span className="small-icon">
          <FlaskConical size={22} aria-hidden="true" />
        </span>
        <div>
          <h2>Una consulta. Cinco perspectivas.</h2>
          <p>
            Los puntajes pertenecen a escalas distintas. Compará los fragmentos
            y su orden, no los valores entre métodos.
          </p>
        </div>
      </div>
      <form
        className="lab-form"
        action="/api/compare"
        method="post"
        onSubmit={compare}
      >
        <label htmlFor="lab-query">Pregunta de comparación</label>
        <textarea
          id="lab-query"
          name="query"
          rows={2}
          required
          maxLength={2000}
          value={labQuery}
          onChange={(event) => setLabQuery(event.target.value)}
          placeholder="Escribí una pregunta técnica sobre las APIs CAMARA"
          aria-describedby="lab-hint"
        />
        <div className="lab-form-bottom">
          <p id="lab-hint">
            Cada comparación prepara una búsqueda en inglés y comparte los
            candidatos entre los cinco métodos: consume dos consultas de tu
            cuota diaria.
          </p>
          <button
            className="primary-button"
            type="submit"
            disabled={busy || !hasCorpus || catalogLoading}
          >
            {busy ? "Comparando…" : "Comparar métodos"}
            <ArrowRight size={17} aria-hidden="true" />
          </button>
        </div>
      </form>
      {labComparison?.retrieval_query && (
        <p className="notice" aria-live="polite">
          Búsqueda en inglés: {labComparison.retrieval_query}
          {labComparison.warning ? ` · ${labComparison.warning}` : ""}
        </p>
      )}
      <LabEvaluation
        key={labComparison?.id ?? "pending"}
        results={labResults}
        comparison={labComparison}
        busy={busy}
        annotator={email}
      />
      <div className="lab-results">
        {methods.map((item) => (
          <section className="method-column" key={item}>
            <div className="method-column-heading">
              <span className="tiny-label">
                {String(methods.indexOf(item) + 1).padStart(2, "0")}
              </span>
              <h3>{labels[item]}</h3>
            </div>
            {labErrors[item] ? (
              <p className="notice error">{labErrors[item]}</p>
            ) : labResults[item] ? (
              <>
                <Timing result={labResults[item]} />
                {labResults[item].warning && (
                  <p className="notice warning">{labResults[item].warning}</p>
                )}
                <Sources sources={labResults[item].sources} compact />
              </>
            ) : (
              <p className="method-placeholder">
                {busy
                  ? "Buscando fragmentos…"
                  : "Los resultados aparecerán acá."}
              </p>
            )}
          </section>
        ))}
      </div>
    </section>
  );
}
