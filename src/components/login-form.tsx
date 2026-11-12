"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  ArrowUpRight,
  BookOpen,
  Eye,
  EyeOff,
  LockKeyhole,
  Network,
} from "lucide-react";

export default function LoginForm({ configured }: { configured: boolean }) {
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [help, setHelp] = useState(false);
  const errorRef = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    document.title = "Ingresar · CAMARA Knowledge";
    const reason = new URLSearchParams(window.location.search).get("error");
    if (reason === "credentials")
      setError("No se pudo iniciar sesión. Revisá tu email y contraseña.");
    if (reason === "access")
      setError(
        "Tu cuenta no está invitada o el acceso todavía no fue configurado. Contactá al administrador.",
      );
  }, []);
  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!configured || busy) return;
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: data.get("email"),
          password: data.get("password"),
        }),
      });
      if (!response.ok) {
        const result = await response.json();
        throw new Error(result.error ?? "No se pudo iniciar sesión.");
      }
      window.location.assign("/");
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "No se pudo conectar. Intentá nuevamente.",
      );
      setBusy(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-story">
        <a className="brand login-brand" href="/login">
          <span className="brand-symbol">
            <Network size={23} aria-hidden="true" />
          </span>
          <span>
            CAMARA<span className="brand-subtitle">KNOWLEDGE</span>
          </span>
        </a>
        <div className="login-story-copy">
          <span className="eyebrow light-eyebrow">
            EL CONOCIMIENTO, CONECTADO
          </span>
          <h1>
            De la especificación
            <br />a la respuesta.
          </h1>
          <p>
            Un espacio para explorar las APIs de CAMARA, entender sus conexiones
            y encontrar la fuente de cada respuesta.
          </p>
          <div className="orbit-art" aria-hidden="true">
            <div className="orbit orbit-one" />
            <div className="orbit orbit-two" />
            <div className="orbit orbit-three" />
            <span className="orbit-core">
              <Network size={40} />
            </span>
            <span className="orbit-dot dot-one" />
            <span className="orbit-dot dot-two" />
            <span className="orbit-dot dot-three" />
            <span className="orbit-caption">OPEN NETWORKS. CLEAR ANSWERS.</span>
          </div>
        </div>
        <footer className="login-story-footer">
          <span>Documentación abierta. Conocimiento verificable.</span>
          <a
            href="https://github.com/camaraproject"
            target="_blank"
            rel="noreferrer"
          >
            CAMARA Project <ArrowUpRight size={15} aria-hidden="true" />
          </a>
        </footer>
      </section>
      <section className="login-panel" aria-labelledby="login-title">
        <div className="login-form-wrap">
          <span className="small-icon">
            <LockKeyhole size={22} aria-hidden="true" />
          </span>
          <span className="eyebrow">TU ESPACIO DE INVESTIGACIÓN</span>
          <h2 id="login-title">Bienvenido de nuevo.</h2>
          <p className="muted">
            Ingresá con tu cuenta invitada para empezar a explorar.
          </p>
          {!configured && (
            <div className="notice warning">
              El acceso está pendiente de configuración. El administrador debe
              conectar Supabase antes de iniciar sesión.
            </div>
          )}
          <form
            method="post"
            action="/api/auth/login"
            onSubmit={submit}
            aria-labelledby="login-title"
            aria-busy={busy}
          >
            <div className="field">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="username"
                spellCheck={false}
                autoCapitalize="none"
                required
                placeholder="tu@email.com"
                disabled={!configured}
                onChange={() => setError("")}
              />
            </div>
            <div className="field">
              <label htmlFor="password">Contraseña</label>
              <div className="password-field">
                <input
                  id="password"
                  name="password"
                  type={visible ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  disabled={!configured}
                  onChange={() => setError("")}
                />
                <button
                  type="button"
                  className="password-toggle"
                  aria-label={
                    visible ? "Ocultar contraseña" : "Mostrar contraseña"
                  }
                  aria-pressed={visible}
                  onClick={() => setVisible((value) => !value)}
                >
                  {visible ? (
                    <EyeOff size={19} aria-hidden="true" />
                  ) : (
                    <Eye size={19} aria-hidden="true" />
                  )}
                </button>
              </div>
            </div>
            {error && (
              <p
                className="notice error"
                role="alert"
                ref={errorRef}
                tabIndex={-1}
              >
                {error}
              </p>
            )}
            <button
              className="primary-button login-submit"
              type="submit"
              disabled={busy || !configured}
            >
              {busy ? "Ingresando…" : "Ingresar al espacio"}
              <ArrowUpRight size={19} aria-hidden="true" />
            </button>
          </form>
          <button
            className="text-button help-button"
            type="button"
            aria-expanded={help}
            aria-controls="access-help"
            onClick={() => setHelp((value) => !value)}
          >
            ¿Necesitás acceso o recuperar tu contraseña?
          </button>
          {help && (
            <p id="access-help" className="notice">
              Contactá al administrador del proyecto para recibir una invitación
              o restablecer tu contraseña. El registro público está cerrado.
            </p>
          )}
          <div className="login-footnote">
            <BookOpen size={17} aria-hidden="true" />
            <span>
              Respuestas con fuentes oficiales y versiones identificadas.
            </span>
          </div>
        </div>
      </section>
    </main>
  );
}
