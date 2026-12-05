"use client";
import { useEffect, useRef, useState } from "react";
import {
  ChevronRight,
  Database,
  FlaskConical,
  Layers3,
  Sparkles,
} from "lucide-react";
import type { View } from "./workspace/types";
import { api } from "./workspace/api";
import { useCatalog } from "./workspace/use-catalog";
import { useChat } from "./workspace/use-chat";
import { useLabComparison } from "./workspace/use-lab-comparison";
import { ChatView } from "./workspace/chat-view";
import { CatalogView } from "./workspace/catalog-view";
import { LabView } from "./workspace/lab-view";
import { CorpusFilters } from "./workspace/corpus-filters";
import { WorkspaceSidebar } from "./workspace/workspace-sidebar";

export default function Workspace({ email }: { email: string }) {
  const [view, setView] = useState<View>("chat");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [announcement, setAnnouncement] = useState("");
  const headingRef = useRef<HTMLHeadingElement>(null);
  const catalogState = useCatalog();
  const {
    catalogLoading,
    catalogError,
    apiFilter,
    version,
    selectedSnapshot,
    activeSnapshot,
    hasCorpus,
  } = catalogState;
  const context = {
    busy,
    setBusy,
    setError,
    setAnnouncement,
    selectedSnapshot,
    apiFilter,
    version,
    hasCorpus,
    catalogLoading,
  };
  useEffect(() => {
    document.title = `${view === "chat" ? "Asistente" : view === "catalog" ? "Catálogo" : "Laboratorio"} · CAMARA Knowledge`;
  }, [view]);
  function navigate(next: View) {
    setView(next);
    setError("");
    requestAnimationFrame(() => headingRef.current?.focus());
  }
  const chat = useChat({ ...context, navigate });
  const lab = useLabComparison(context);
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
  const model = {
    ...catalogState,
    ...chat,
    ...lab,
    busy,
    email,
    navigate,
    logout,
    view,
  };

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-heading">
        Ir al contenido
      </a>
      <WorkspaceSidebar {...model} />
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
            <CorpusFilters {...model} />
          </section>
          {error && (
            <p className="notice error" role="alert">
              {error}
            </p>
          )}
          <p className="visually-hidden" role="status">
            {announcement}
          </p>
          {view === "chat" && <ChatView {...model} />}
          {view === "catalog" && <CatalogView {...model} />}
          {view === "lab" && <LabView {...model} />}
          <footer className="workspace-footer">
            <span>CAMARA Knowledge</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
