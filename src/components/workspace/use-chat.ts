import { useState, useRef, useEffect, type FormEvent } from "react";
import type { Method } from "@/lib/types";
import type { Message, Conversation, View, QueryContext } from "./types";
import { api } from "./api";
import { readChatStream } from "../stream";
export function useChat({
  busy,
  setBusy,
  setError,
  setAnnouncement,
  selectedSnapshot,
  apiFilter,
  version,
  hasCorpus,
  catalogLoading,
  navigate,
}: QueryContext & { navigate: (next: View) => void }) {
  const [method, setMethod] = useState<Method>("rerank");
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState<string>();
  const [messagesCursor, setMessagesCursor] = useState<string | null>(null);
  const historyRequest = useRef(0);
  const skipNextScroll = useRef(false);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [historyError, setHistoryError] = useState("");
  const questionRef = useRef<HTMLTextAreaElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const latestResult = [...messages]
    .reverse()
    .find((message) => message.result)?.result;
  useEffect(() => {
    void loadHistory();
  }, []);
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
  return {
    method,
    setMethod,
    query,
    setQuery,
    messages,
    conversationId,
    messagesCursor,
    conversations,
    historyError,
    questionRef,
    endRef,
    latestResult,
    newConversation,
    openConversation,
    loadOlder,
    send,
  };
}
