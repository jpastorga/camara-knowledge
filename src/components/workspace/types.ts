import { ShieldCheck, Layers3, BookOpen } from "lucide-react";
import type { Method, Source, SearchResult } from "@/lib/types";
import type { Dispatch, SetStateAction } from "react";
export type View = "chat" | "catalog" | "lab";
export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: Source[];
  result?: SearchResult;
};
export type Conversation = { id: string; title: string; created_at: string };
export const labels: Record<Method, string> = {
  bm25: "BM25",
  semantic: "Semántica",
  hybrid: "Híbrida",
  rerank: "Híbrida + LLM",
  cross_encoder: "Híbrida + Cross-Encoder",
};
export const examples = [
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

export type QueryContext = {
  busy: boolean;
  setBusy: Dispatch<SetStateAction<boolean>>;
  setError: Dispatch<SetStateAction<string>>;
  setAnnouncement: Dispatch<SetStateAction<string>>;

  selectedSnapshot: string;
  apiFilter: string;
  version: string;
  hasCorpus: boolean;
  catalogLoading: boolean;
};
