import type { WorkspaceModel } from "./model";
type Props = Pick<
  WorkspaceModel,
  | "selectedSnapshot"
  | "busy"
  | "catalogLoading"
  | "hasCorpus"
  | "setSnapshot"
  | "setApiFilter"
  | "setVersion"
  | "catalog"
  | "apiFilter"
  | "apiNames"
  | "version"
  | "versions"
>;
export function CorpusFilters({
  selectedSnapshot,
  busy,
  catalogLoading,
  hasCorpus,
  setSnapshot,
  setApiFilter,
  setVersion,
  catalog,
  apiFilter,
  apiNames,
  version,
  versions,
}: Props) {
  return (
    <div className="filter-grid">
      <div className="field">
        <label htmlFor="snapshot">Corpus</label>
        <select
          id="snapshot"
          name="snapshot"
          value={selectedSnapshot}
          disabled={busy || catalogLoading || !hasCorpus}
          onChange={(event) => {
            setSnapshot(event.target.value);
            setApiFilter("");
            setVersion("");
          }}
        >
          <option value="" disabled>
            Sin corpus publicado
          </option>
          {catalog.snapshots.map((item) => (
            <option key={item.id} value={item.id}>
              {item.label}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="api-filter">API</label>
        <select
          id="api-filter"
          name="api"
          value={apiFilter}
          disabled={busy || catalogLoading}
          onChange={(event) => {
            setApiFilter(event.target.value);
            setVersion("");
          }}
        >
          <option value="">Todas las APIs</option>
          {apiNames.map((item) => (
            <option key={item}>{item}</option>
          ))}
        </select>
      </div>
      <div className="field">
        <label htmlFor="version">Versión</label>
        <select
          id="version"
          name="version"
          value={version}
          disabled={busy || catalogLoading}
          onChange={(event) => setVersion(event.target.value)}
        >
          <option value="">Todas las versiones</option>
          {versions.map((item) => (
            <option key={item}>{item}</option>
          ))}
        </select>
      </div>
    </div>
  );
}
