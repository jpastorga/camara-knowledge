import { useState, type FormEvent } from "react";
import { methods, type Method, type SearchResult } from "@/lib/types";
import type { LabComparison } from "../lab-evaluation";
import type { QueryContext } from "./types";
import { api } from "./api";
export function useLabComparison({
  busy,
  setBusy,
  setError,
  setAnnouncement,
  selectedSnapshot,
  apiFilter,
  version,
  hasCorpus,
  catalogLoading,
}: QueryContext) {
  const [labQuery, setLabQuery] = useState("");
  const [labComparison, setLabComparison] = useState<LabComparison>();
  const [labResults, setLabResults] = useState<
    Partial<Record<Method, SearchResult>>
  >({});
  const [labErrors, setLabErrors] = useState<Partial<Record<Method, string>>>(
    {},
  );
  async function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !labQuery.trim() || !hasCorpus || catalogLoading) return;
    setBusy(true);
    setLabComparison(undefined);
    setError("");
    setLabResults({});
    setLabErrors({});
    setAnnouncement("");
    // The four strategies share one English query, as the chat does.
    let prepared: { query: string; warning?: string };
    try {
      prepared = await api("/api/prepare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: labQuery.trim() }),
      });
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "No se pudo preparar la búsqueda.",
      );
      setBusy(false);
      return;
    }
    setLabComparison({
      id: crypto.randomUUID(),
      query: labQuery.trim(),
      retrieval_query: prepared.query,
      warning: prepared.warning,
      snapshot: selectedSnapshot,
      api: apiFilter || undefined,
      version: version || undefined,
    });
    await Promise.all(
      methods.map(async (current) => {
        try {
          const result = await api<SearchResult>("/api/search", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              query: prepared.query,
              method: current,
              snapshot: selectedSnapshot,
              api: apiFilter || undefined,
              version: version || undefined,
            }),
          });
          setLabResults((previous) => ({ ...previous, [current]: result }));
        } catch (failure) {
          setLabErrors((previous) => ({
            ...previous,
            [current]:
              failure instanceof Error
                ? failure.message
                : "No se pudo recuperar.",
          }));
        }
      }),
    );
    setBusy(false);
    setAnnouncement(
      "Comparación completada. Revisá los resultados de cada método.",
    );
  }
  return {
    labQuery,
    setLabQuery,
    labComparison,
    labResults,
    labErrors,
    compare,
  };
}
