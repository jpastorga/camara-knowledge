import { ArrowDown, ArrowRight, ArrowUpRight, Network } from "lucide-react";
import { methods } from "@/lib/types";
import { examples, labels } from "./types";
import { Sources, Timing, citedText } from "./source-evidence";
import type { WorkspaceModel } from "./model";
type Props = Pick<
  WorkspaceModel,
  | "busy"
  | "catalogLoading"
  | "email"
  | "endRef"
  | "hasCorpus"
  | "latestResult"
  | "loadOlder"
  | "messages"
  | "messagesCursor"
  | "method"
  | "query"
  | "questionRef"
  | "send"
  | "setMethod"
  | "setQuery"
>;
export function ChatView({
  busy,
  catalogLoading,
  email,
  endRef,
  hasCorpus,
  latestResult,
  loadOlder,
  messages,
  messagesCursor,
  method,
  query,
  questionRef,
  send,
  setMethod,
  setQuery,
}: Props) {
  return (
    <div className="chat-layout">
      <section className="chat-main" aria-labelledby="conversation-heading">
        <div className="section-title">
          <h2 id="conversation-heading">
            {messages.length ? "Conversación" : "¿Qué querés descubrir?"}
          </h2>
          <span className="pill">Fuentes verificables</span>
        </div>
        {!messages.length ? (
          <div className="welcome-area">
            <div className="welcome-mark">
              <Network size={34} aria-hidden="true" />
            </div>
            <h3>
              El conocimiento empieza
              <br />
              con una buena pregunta.
            </h3>
            <p>
              Explorá capacidades, compará operaciones o consultá detalles de
              una especificación.
            </p>
            <div className="suggestions">
              {examples.map(({ icon: Icon, category, query: example }) => (
                <button
                  className="suggestion"
                  type="button"
                  key={example}
                  onClick={() => {
                    setQuery(example);
                    questionRef.current?.focus();
                  }}
                >
                  <span className="suggestion-category">
                    <Icon size={15} aria-hidden="true" />
                    {category}
                  </span>
                  <span>{example}</span>
                  <ArrowUpRight size={16} aria-hidden="true" />
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="messages" aria-busy={busy}>
            {messagesCursor && (
              <button
                type="button"
                className="text-button"
                disabled={busy}
                onClick={() => void loadOlder()}
              >
                Cargar mensajes anteriores
              </button>
            )}
            {messages.map((message) => (
              <article
                key={message.id}
                className={`message message-${message.role}`}
              >
                <div className="message-label">
                  {message.role === "user" ? (
                    <>
                      <span className="message-avatar user-avatar">
                        {email.charAt(0).toUpperCase() || "U"}
                      </span>
                      Vos
                    </>
                  ) : (
                    <>
                      <span className="message-avatar">
                        <Network size={16} aria-hidden="true" />
                      </span>
                      CAMARA Knowledge
                      <span className="model-label">
                        RESPUESTA FUNDAMENTADA
                      </span>
                    </>
                  )}
                </div>
                <div className="message-content">
                  {message.content ? (
                    citedText(message.content, message.sources ?? [])
                  ) : busy ? (
                    <span className="thinking">
                      Consultando la documentación…
                    </span>
                  ) : (
                    <span className="muted">
                      No se completó esta respuesta.
                    </span>
                  )}
                </div>
                {message.result?.warning && (
                  <p className="notice warning">{message.result.warning}</p>
                )}
                {message.role === "assistant" &&
                  message.sources?.length > 0 && (
                    <details className="message-sources">
                      <summary>
                        {message.sources.length} fuentes utilizadas{" "}
                        <ArrowDown size={13} aria-hidden="true" />
                      </summary>
                      <Sources sources={message.sources} compact />
                    </details>
                  )}
              </article>
            ))}
            <div ref={endRef} />
          </div>
        )}
        <form
          className="composer"
          method="post"
          action="/api/chat"
          onSubmit={send}
          aria-labelledby="question-label"
        >
          <div className="composer-top">
            <label id="question-label" htmlFor="question">
              Tu pregunta
            </label>
            <span>ES / EN</span>
          </div>
          <textarea
            ref={questionRef}
            id="question"
            name="query"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Por ejemplo: ¿cómo verifico la ubicación de un dispositivo?"
            required
            maxLength={2000}
            rows={3}
            aria-describedby="question-hint"
          />
          <div className="composer-bottom">
            <span id="question-hint">
              {query.length}/2000 · Cada respuesta incluye su procedencia.
            </span>
            <button
              type="submit"
              className="send-button"
              disabled={busy || !hasCorpus || catalogLoading}
            >
              {busy ? "Consultando…" : "Consultar"}
              <ArrowRight size={18} aria-hidden="true" />
            </button>
          </div>
        </form>
        <p className="disclaimer">
          Verificá los detalles importantes en la especificación original. Las
          APIs experimentales pueden cambiar.
        </p>
      </section>
      <aside className="retrieval-sidebar">
        <div className="section-title">
          <h2>Cómo buscamos</h2>
          <span className="tiny-label">RAG</span>
        </div>
        <p className="muted small">Elegí el método para tu próxima consulta.</p>
        <fieldset className="method-options">
          <legend className="visually-hidden">Método de recuperación</legend>
          {methods.map((item) => (
            <div
              key={item}
              className={
                method === item ? "method-option chosen" : "method-option"
              }
            >
              <input
                id={`method-${item}`}
                name="method"
                type="radio"
                value={item}
                checked={method === item}
                onChange={() => setMethod(item)}
                disabled={busy}
              />
              <label htmlFor={`method-${item}`}>
                {labels[item]}
                <span>
                  {item === "bm25"
                    ? "Coincidencias de términos"
                    : item === "semantic"
                      ? "Similitud de significado"
                      : item === "hybrid"
                        ? "Dos búsquedas, un ranking"
                        : "Una segunda lectura de relevancia"}
                </span>
              </label>
            </div>
          ))}
        </fieldset>
        <div className="pipeline-note">
          <span className="eyebrow">DEL CORPUS A TU RESPUESTA</span>
          <ol role="list">
            <li>
              <span>01</span>Recuperar candidatos
            </li>
            <li>
              <span>02</span>Ordenar por relevancia
            </li>
            <li>
              <span>03</span>Responder con fuentes
            </li>
          </ol>
        </div>
        {latestResult && (
          <div className="latest-retrieval">
            <h3>Última recuperación</h3>
            <p className="small">
              {labels[latestResult.method]} · {latestResult.sources.length}{" "}
              fragmentos
            </p>
            <span
              className={`pill ${latestResult.rerank_applied ? "success" : ""}`}
            >
              {latestResult.rerank_applied
                ? "Reranking aplicado"
                : "Sin reranking"}
            </span>
            <Timing result={latestResult} />
          </div>
        )}
      </aside>
    </div>
  );
}
