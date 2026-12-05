import { useState, useEffect } from "react";
import type { Catalog } from "@/lib/types";
import { api } from "./api";
export function useCatalog() {
  const [catalog, setCatalog] = useState<Catalog>({ snapshots: [], apis: [] });
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState("");
  const [snapshot, setSnapshot] = useState("");
  const [apiFilter, setApiFilter] = useState("");
  const [version, setVersion] = useState("");
  const [catalogQuery, setCatalogQuery] = useState("");
  const selectedSnapshot = snapshot || catalog.snapshots[0]?.id || "";
  const activeSnapshot = catalog.snapshots.find(
    (item) => item.id === selectedSnapshot,
  );
  const apiNames = [...new Set(catalog.apis.map((item) => item.api))].sort();
  const versions = [
    ...new Set(
      catalog.apis
        .filter((item) => !apiFilter || item.api === apiFilter)
        .map((item) => item.version),
    ),
  ].sort();
  const filteredAPIs = catalog.apis.filter((item) =>
    `${item.api} ${item.version}`
      .toLowerCase()
      .includes(catalogQuery.toLowerCase()),
  );
  const hasCorpus = catalog.snapshots.length > 0;

  useEffect(() => {
    const controller = new AbortController();
    setCatalogLoading(true);
    setCatalogError("");
    api<Catalog>(
      `/api/catalog${snapshot ? `?snapshot=${encodeURIComponent(snapshot)}` : ""}`,
      { signal: controller.signal },
    )
      .then((value) => {
        setCatalog(value);
        setCatalogLoading(false);
      })
      .catch((failure) => {
        if (!controller.signal.aborted) {
          setCatalogError(failure.message);
          setCatalogLoading(false);
        }
      });
    return () => controller.abort();
  }, [snapshot]);
  return {
    catalog,
    catalogLoading,
    catalogError,
    setSnapshot,
    apiFilter,
    setApiFilter,
    version,
    setVersion,
    catalogQuery,
    setCatalogQuery,
    selectedSnapshot,
    activeSnapshot,
    apiNames,
    versions,
    filteredAPIs,
    hasCorpus,
  };
}
