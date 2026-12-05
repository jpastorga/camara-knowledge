import { ArrowUpRight, Network, Search } from "lucide-react";
import type { WorkspaceModel } from "./model";
type Props = Pick<
  WorkspaceModel,
  | "activeSnapshot"
  | "busy"
  | "catalog"
  | "catalogQuery"
  | "filteredAPIs"
  | "hasCorpus"
  | "navigate"
  | "questionRef"
  | "setApiFilter"
  | "setCatalogQuery"
  | "setVersion"
>;
export function CatalogView({
  activeSnapshot,
  busy,
  catalog,
  catalogQuery,
  filteredAPIs,
  hasCorpus,
  navigate,
  questionRef,
  setApiFilter,
  setCatalogQuery,
  setVersion,
}: Props) {
  return (
    <section className="catalog-view">
      <div className="section-title">
        <h2>Documentación disponible</h2>
        <span className="pill">
          {catalog.apis.length} combinaciones de API y versión
        </span>
      </div>
      <search className="catalog-search">
        <label htmlFor="catalog-search">Buscar API o versión</label>
        <div className="search-input">
          <Search size={18} aria-hidden="true" />
          <input
            id="catalog-search"
            name="catalog-query"
            type="search"
            value={catalogQuery}
            onChange={(event) => setCatalogQuery(event.target.value)}
            placeholder="Number Verification, SIM Swap…"
          />
        </div>
      </search>
      {filteredAPIs.length ? (
        <div className="api-grid">
          {filteredAPIs.map((item, index) => (
            <article className="api-card" key={`${item.api}-${item.version}`}>
              <div className="api-card-top">
                <span className="api-index">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <span
                  className={`pill ${item.experimental ? "experimental" : "success"}`}
                >
                  {item.experimental ? "Experimental" : "Publicada"}
                </span>
              </div>
              <span className="api-card-icon">
                <Network size={24} aria-hidden="true" />
              </span>
              <h3>{item.api}</h3>
              <p className="mono">Versión {item.version}</p>
              <button
                className="text-button"
                type="button"
                disabled={busy}
                onClick={() => {
                  setApiFilter(item.api);
                  setVersion(item.version);
                  navigate("chat");
                  questionRef.current?.focus();
                }}
              >
                Consultar esta API
                <ArrowUpRight size={16} aria-hidden="true" />
              </button>
            </article>
          ))}
        </div>
      ) : (
        <div className="empty-state">
          <Search size={27} aria-hidden="true" />
          <h3>
            {hasCorpus
              ? "No hay coincidencias."
              : "La biblioteca está lista para recibir documentación."}
          </h3>
          <p>
            {hasCorpus
              ? "Probá con otro nombre de API o versión."
              : "El catálogo se completará con la primera ingesta publicada."}
          </p>
        </div>
      )}
      {activeSnapshot && (
        <details className="coverage-details">
          <summary>Ver cobertura y procedencia del corpus</summary>
          <p className="small">
            Snapshot <span className="mono">{activeSnapshot.id}</span> ·{" "}
            {new Date(activeSnapshot.created_at).toLocaleDateString("es-AR")}
          </p>
          <pre>{JSON.stringify(activeSnapshot.coverage, null, 2)}</pre>
        </details>
      )}
    </section>
  );
}
