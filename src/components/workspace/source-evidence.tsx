import type { ReactNode } from "react";
import { ArrowUpRight } from "lucide-react";
import type { Source, SearchResult } from "@/lib/types";
function sourceURL(source: Source) {
  try {
    const url = new URL(source.source_url);
    return url.protocol === "https:" &&
      url.hostname === "github.com" &&
      url.pathname.startsWith("/camaraproject/")
      ? url.href
      : undefined;
  } catch {
    return undefined;
  }
}
export function citedText(content: string, sources: Source[]): ReactNode[] {
  return content.split(/(\[\d+\])/g).map((text, index) => {
    const match = text.match(/^\[(\d+)\]$/);
    const source = match ? sources[Number(match[1]) - 1] : undefined;
    const href = source && sourceURL(source);
    return href ? (
      <a
        key={index}
        className="inline-citation"
        href={href}
        target="_blank"
        rel="noreferrer"
        aria-label={`Fuente ${match![1]}: ${source?.title ?? "Documento"}`}
      >
        {text}
      </a>
    ) : (
      text
    );
  });
}
export function Sources({
  sources,
  compact = false,
}: {
  sources: Source[];
  compact?: boolean;
}) {
  if (!sources.length)
    return (
      <p className="muted small">
        No se recuperaron fragmentos para esta consulta.
      </p>
    );
  return (
    <ol
      role="list"
      className={`sources-list ${compact ? "compact-sources" : ""}`}
    >
      {sources.map((source, index) => (
        <li key={source.id} className="source-card">
          <div className="source-heading">
            <span className="source-number">
              {String(index + 1).padStart(2, "0")}
            </span>
            <div>
              <span className="source-api">
                {source.api} <span className="mono">{source.version}</span>
              </span>
              <h3>
                {sourceURL(source) ? (
                  <a href={sourceURL(source)} target="_blank" rel="noreferrer">
                    {source.title}
                    <ArrowUpRight size={14} aria-hidden="true" />
                  </a>
                ) : (
                  source.title
                )}
              </h3>
            </div>
          </div>
          <div className="source-scores">
            <span>
              Puntaje <strong>{Number(source.score).toFixed(4)}</strong>
            </span>
            {source.hybrid_rank !== undefined && (
              <span>
                Posición híbrida <strong>{source.hybrid_rank}</strong>
              </span>
            )}
            {source.rerank_score !== undefined && (
              <span>
                {source.rerank_score_type === "logit"
                  ? "Cross-Encoder (logit)"
                  : "Reranking"}{" "}
                <strong>{source.rerank_score.toFixed(4)}</strong>
              </span>
            )}
          </div>
          <details>
            <summary>Ver fragmento</summary>
            <pre className="source-content">{source.content}</pre>
          </details>
        </li>
      ))}
    </ol>
  );
}
export function Timing({ result }: { result: SearchResult }) {
  return (
    <div className="timing-row">
      {Object.entries(result.timings).map(([key, value]) => (
        <span key={key}>
          {key.replaceAll("_", " ")} <strong>{Math.round(value)} ms</strong>
        </span>
      ))}
    </div>
  );
}
