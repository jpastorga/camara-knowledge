"use client";

import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  ChevronRight,
  Database,
  FlaskConical,
  Layers3,
  LogOut,
  MessageSquare,
  Network,
  Plus,
  Search,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  methods,
  type Catalog,
  type Method,
  type SearchResult,
  type Source,
} from "@/lib/types";
import { readChatStream } from "./stream";
import LabEvaluation, { type LabComparison } from "./lab-evaluation";

type View = "chat" | "catalog" | "lab";
type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: Source[];
  result?: SearchResult;
};
type Conversation = { id: string; title: string; created_at: string };
const labels: Record<Method, string> = {
  bm25: "BM25",
  semantic: "Semántica",
  hybrid: "Híbrida",
  rerank: "Híbrida + reranking",
};
const examples = [
  {
    icon: ShieldCheck,
    category: "IDENTIDAD Y SEGURIDAD",
    query: "¿Qué flujo de autenticación utiliza Number Verification?",
  },
  {
    icon: Layers3,
    category: "COMPARAR CAPACIDADES",
    query: "¿Qué diferencia hay entre SIM Swap Check y Retrieve Date?",
  },
  {
    icon: BookOpen,
    category: "ENTENDER LA ESPECIFICACIÓN",
    query: "¿Cómo se representan los errores en las APIs CAMARA?",
  },
];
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
function citedText(content: string, sources: Source[]): ReactNode[] {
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
async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { cache: "no-store", ...init });
  if (response.status === 401) {
    window.location.assign("/login");
    throw new Error("La sesión expiró. Volvé a ingresar.");
  }
  const value = await response.json();
  if (!response.ok)
    throw new Error(value.error ?? "No se pudo completar la solicitud.");
  return value as T;
}
function Sources({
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
                Reranking <strong>{source.rerank_score.toFixed(4)}</strong>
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
function Timing({ result }: { result: SearchResult }) {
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

export default function Workspace({ email }: { email: string }) {
  const [view, setView] = useState<View>("chat");
  const [catalog, setCatalog] = useState<Catalog>({ snapshots: [], apis: [] });
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState("");
  const [snapshot, setSnapshot] = useState("");
  const [apiFilter, setApiFilter] = useState("");
  const [version, setVersion] = useState("");
  const [method, setMethod] = useState<Method>("rerank");
  const [query, setQuery] = useState("");
  const [catalogQuery, setCatalogQuery] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState<string>();
  const [messagesCursor, setMessagesCursor] = useState<string | null>(null);
  const historyRequest = useRef(0);
  const skipNextScroll = useRef(false);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [historyError, setHistoryError] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [announcement, setAnnouncement] = useState("");
  const [labQuery, setLabQuery] = useState("");
  const [labComparison, setLabComparison] = useState<LabComparison>();
  const [labResults, setLabResults] = useState<
    Partial<Record<Method, SearchResult>>
  >({});
  const [labErrors, setLabErrors] = useState<Partial<Record<Method, string>>>(
    {},
  );
  const questionRef = useRef<HTMLTextAreaElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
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
  const latestResult = [...messages]
    .reverse()
    .find((message) => message.result)?.result;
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
  useEffect(() => {
    void loadHistory();
  }, []);
  useEffect(() => {
    document.title = `${view === "chat" ? "Asistente" : view === "catalog" ? "Catálogo" : "Laboratorio"} · CAMARA Knowledge`;
  }, [view]);
  useEffect(() => {
    if (skipNextScroll.current) {
      skipNextScroll.current = false;
      return;
    }
    if (messages.length)
      endRef.current?.scrollIntoView({ block: "nearest", behavior: "instant" });
  }, [messages.length]);
  async function loadHistory() {
    const requestId = ++historyRequest.current;
    try {
      const result = await api<{ conversations: Conversation[] }>(
        "/api/conversations",
      );
      if (requestId !== historyRequest.current) return;
      setConversations(result.conversations);
      setHistoryError("");
    } catch {
      if (requestId === historyRequest.current)
        setHistoryError("No se pudo cargar el historial.");
    }
  }
  function navigate(next: View) {
    setView(next);
    setError("");
    requestAnimationFrame(() => headingRef.current?.focus());
  }
  function newConversation() {
    if (busy) return;
    setMessages([]);
    setConversationId(undefined);
    setMessagesCursor(null);
    setQuery("");
    navigate("chat");
    requestAnimationFrame(() => questionRef.current?.focus());
  }
  async function openConversation(id: string) {
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      const result = await api<{
        messages: Message[];
        next_cursor?: string | null;
      }>(`/api/conversations/${id}`);
      setMessages(result.messages);
      setMessagesCursor(result.next_cursor ?? null);
      setConversationId(id);
      navigate("chat");
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "No se pudo abrir la conversación.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function loadOlder() {
    if (busy || !conversationId || !messagesCursor) return;
    setBusy(true);
    setError("");
    try {
      const result = await api<{
        messages: Message[];
        next_cursor: string | null;
      }>(
        `/api/conversations/${conversationId}?cursor=${encodeURIComponent(messagesCursor)}`,
      );
      skipNextScroll.current = true;
      setMessages((previous) => [...result.messages, ...previous]);
      setMessagesCursor(result.next_cursor);
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "No se pudo cargar el historial anterior.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function logout() {
    try {
      await api("/api/auth/logout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      window.location.assign("/login");
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "No se pudo cerrar la sesión.",
      );
    }
  }
  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !query.trim() || !hasCorpus || catalogLoading) return;
    setBusy(true);
    setError("");
    setAnnouncement("");
    const question = query.trim();
    const assistantId = crypto.randomUUID();
    setMessages((previous) => [
      ...previous,
      { id: crypto.randomUUID(), role: "user", content: question, sources: [] },
      { id: assistantId, role: "assistant", content: "", sources: [] },
    ]);
    setQuery("");
    let complete = false;
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: question,
          method,
          snapshot: selectedSnapshot,
          api: apiFilter || undefined,
          version: version || undefined,
          conversation_id: conversationId,
        }),
      });
      if (response.status === 401) {
        window.location.assign("/login");
        throw new Error("La sesión expiró.");
      }
      if (!response.ok) {
        const result = await response.json();
        throw new Error(result.error ?? "No se pudo generar la respuesta.");
      }
      if (!response.body)
        throw new Error("No se recibió la respuesta del servidor.");
      await readChatStream(response.body, (message) => {
        if (message.type === "error") throw new Error(message.message);
        if (message.type === "sources") {
          setConversationId(message.conversation_id);
          setMessages((previous) =>
            previous.map((item) =>
              item.id === assistantId
                ? {
                    ...item,
                    sources: message.result.sources,
                    result: message.result,
                  }
                : item,
            ),
          );
        }
        if (message.type === "delta")
          setMessages((previous) =>
            previous.map((item) =>
              item.id === assistantId
                ? { ...item, content: item.content + message.text }
                : item,
            ),
          );
        if (message.type === "done") {
          complete = true;
          setAnnouncement(
            "Respuesta completada. Las fuentes están disponibles junto al mensaje.",
          );
        }
      });
      if (!complete)
        throw new Error(
          "La respuesta se interrumpió. Podés volver a consultar.",
        );
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "No se pudo conectar. Intentá nuevamente.",
      );
    } finally {
      setBusy(false);
      void loadHistory();
    }
  }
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
  const filters = (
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

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-heading">
        Ir al contenido
      </a>
      <aside className="sidebar">
        <a className="brand" href="/">
          <span className="brand-symbol">
            <Network size={23} aria-hidden="true" />
          </span>
          <span>
            CAMARA<span className="brand-subtitle">KNOWLEDGE</span>
          </span>
        </a>
        <span className="sidebar-label">ESPACIO DE TRABAJO</span>
        <nav className="main-nav" aria-label="Navegación principal">
          {(
            [
              { key: "chat", title: "Asistente", icon: MessageSquare },
              { key: "catalog", title: "Catálogo de APIs", icon: BookOpen },
              { key: "lab", title: "Laboratorio", icon: FlaskConical },
            ] as const
          ).map((item) => (
            <button
              key={item.key}
              type="button"
              className={view === item.key ? "nav-item active" : "nav-item"}
              aria-current={view === item.key ? "page" : undefined}
              onClick={() => navigate(item.key)}
            >
              <item.icon size={19} aria-hidden="true" />
              {item.title}
              {view === item.key && <span className="nav-indicator" />}
            </button>
          ))}
        </nav>
        <button
          type="button"
          className="new-chat"
          disabled={busy}
          onClick={newConversation}
        >
          <Plus size={17} aria-hidden="true" />
          Nueva conversación
        </button>
        <div className="history">
          <span className="sidebar-label">CONVERSACIONES RECIENTES</span>
          {historyError && <p className="sidebar-muted">{historyError}</p>}
          {!historyError && !conversations.length && (
            <p className="sidebar-muted">Tus consultas aparecerán acá.</p>
          )}
          <ul role="list">
            {conversations.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  className={
                    conversationId === item.id
                      ? "history-item selected"
                      : "history-item"
                  }
                  disabled={busy}
                  onClick={() => void openConversation(item.id)}
                >
                  <MessageSquare size={14} aria-hidden="true" />
                  <span>{item.title}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div className="sidebar-bottom">
          <a
            className="external-project"
            href="https://github.com/camaraproject"
            target="_blank"
            rel="noreferrer"
          >
            CAMARA Project
            <ArrowUpRight size={15} aria-hidden="true" />
          </a>
          <div className="account">
            <span className="avatar">
              {email.charAt(0).toUpperCase() || "U"}
            </span>
            <div>
              <strong>Cuenta invitada</strong>
              <span>{email}</span>
            </div>
            <button
              type="button"
              className="icon-button"
              aria-label="Cerrar sesión"
              onClick={() => void logout()}
            >
              <LogOut size={18} aria-hidden="true" />
            </button>
          </div>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div className="breadcrumb">
            Knowledge <ChevronRight size={14} aria-hidden="true" />
            <span>
              {view === "chat"
                ? "Asistente"
                : view === "catalog"
                  ? "Catálogo de APIs"
                  : "Laboratorio"}
            </span>
          </div>
          <span className="topbar-badge">
            <span className="status-dot" />
            ACCESO POR INVITACIÓN
          </span>
        </header>
        <main className="main-content">
          <div className="page-heading">
            <div>
              <span className="eyebrow">
                {view === "chat"
                  ? "EXPLORAR. ENTENDER. CONECTAR."
                  : view === "catalog"
                    ? "EL CORPUS, A LA VISTA."
                    : "RECUPERACIÓN BAJO LA LUPA."}
              </span>
              <h1 id="main-heading" tabIndex={-1} ref={headingRef}>
                {view === "chat"
                  ? "Tu conexión con las APIs."
                  : view === "catalog"
                    ? "Catálogo de APIs."
                    : "De la búsqueda a la evidencia."}
              </h1>
              <p>
                {view === "chat"
                  ? "Preguntá en lenguaje natural. Encontrá respuestas con fuentes oficiales."
                  : view === "catalog"
                    ? "Explorá las APIs y versiones disponibles en el corpus seleccionado."
                    : "Compará cuatro estrategias sobre una misma pregunta y un mismo corpus."}
              </p>
            </div>
            <span className="heading-icon">
              {view === "lab" ? (
                <FlaskConical size={26} aria-hidden="true" />
              ) : view === "catalog" ? (
                <Database size={26} aria-hidden="true" />
              ) : (
                <Sparkles size={26} aria-hidden="true" />
              )}
            </span>
          </div>
          {catalogLoading && (
            <div className="loading-line">
              <progress aria-label="Cargando corpus" />
              <span>Cargando documentación disponible…</span>
            </div>
          )}
          {catalogError && (
            <div className="notice error" role="alert">
              {catalogError} El catálogo estará disponible cuando la base esté
              configurada.
            </div>
          )}
          {!catalogLoading && !catalogError && !hasCorpus && (
            <div className="notice empty-corpus">
              <Database size={21} aria-hidden="true" />
              <div>
                <strong>Todavía no hay un corpus publicado.</strong>
                <p>
                  La ingesta de documentación debe completarse antes de realizar
                  consultas. Acá aparecerán las APIs y las versiones
                  disponibles.
                </p>
              </div>
            </div>
          )}
          <section className="corpus-panel">
            <div className="section-overline">
              <span>
                <Layers3 size={15} aria-hidden="true" />
                CONTEXTO DE CONSULTA
              </span>
              {activeSnapshot && (
                <span className="corpus-count">
                  {activeSnapshot.chunks_count.toLocaleString("es-AR")}{" "}
                  fragmentos
                </span>
              )}
            </div>
            {filters}
          </section>
          {error && (
            <p className="notice error" role="alert">
              {error}
            </p>
          )}
          <p className="visually-hidden" role="status">
            {announcement}
          </p>
          {view === "chat" && (
            <div className="chat-layout">
              <section
                className="chat-main"
                aria-labelledby="conversation-heading"
              >
                <div className="section-title">
                  <h2 id="conversation-heading">
                    {messages.length
                      ? "Conversación"
                      : "¿Qué querés descubrir?"}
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
                      Explorá capacidades, compará operaciones o consultá
                      detalles de una especificación.
                    </p>
                    <div className="suggestions">
                      {examples.map(
                        ({ icon: Icon, category, query: example }) => (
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
                        ),
                      )}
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
                          <p className="notice warning">
                            {message.result.warning}
                          </p>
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
                      {query.length}/2000 · Cada respuesta incluye su
                      procedencia.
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
                  Verificá los detalles importantes en la especificación
                  original. Las APIs experimentales pueden cambiar.
                </p>
              </section>
              <aside className="retrieval-sidebar">
                <div className="section-title">
                  <h2>Cómo buscamos</h2>
                  <span className="tiny-label">RAG</span>
                </div>
                <p className="muted small">
                  Elegí el método para tu próxima consulta.
                </p>
                <fieldset className="method-options">
                  <legend className="visually-hidden">
                    Método de recuperación
                  </legend>
                  {methods.map((item) => (
                    <div
                      key={item}
                      className={
                        method === item
                          ? "method-option chosen"
                          : "method-option"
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
                      {labels[latestResult.method]} ·{" "}
                      {latestResult.sources.length} fragmentos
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
          )}
          {view === "catalog" && (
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
                    <article
                      className="api-card"
                      key={`${item.api}-${item.version}`}
                    >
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
                    {new Date(activeSnapshot.created_at).toLocaleDateString(
                      "es-AR",
                    )}
                  </p>
                  <pre>{JSON.stringify(activeSnapshot.coverage, null, 2)}</pre>
                </details>
              )}
            </section>
          )}
          {view === "lab" && (
            <section className="lab-view">
              <div className="lab-intro">
                <span className="small-icon">
                  <FlaskConical size={22} aria-hidden="true" />
                </span>
                <div>
                  <h2>Una consulta. Cuatro perspectivas.</h2>
                  <p>
                    Los puntajes pertenecen a escalas distintas. Compará los
                    fragmentos y su orden, no los valores entre métodos.
                  </p>
                </div>
              </div>
              <form
                className="lab-form"
                action="/api/search"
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
                    Cada comparación prepara una búsqueda en inglés y realiza
                    cuatro búsquedas: consume cinco consultas de tu cuota
                    diaria.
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
                          <p className="notice warning">
                            {labResults[item].warning}
                          </p>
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
          )}
          <footer className="workspace-footer">
            <span>CAMARA Knowledge</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
