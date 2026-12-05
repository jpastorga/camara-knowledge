import {
  ArrowUpRight,
  BookOpen,
  FlaskConical,
  LogOut,
  MessageSquare,
  Network,
  Plus,
} from "lucide-react";
import type { WorkspaceModel } from "./model";
type Props = Pick<
  WorkspaceModel,
  | "email"
  | "view"
  | "navigate"
  | "busy"
  | "newConversation"
  | "conversations"
  | "historyError"
  | "conversationId"
  | "openConversation"
  | "logout"
>;
export function WorkspaceSidebar({
  email,
  view,
  navigate,
  busy,
  newConversation,
  conversations,
  historyError,
  conversationId,
  openConversation,
  logout,
}: Props) {
  return (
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
          <span className="avatar">{email.charAt(0).toUpperCase() || "U"}</span>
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
  );
}
