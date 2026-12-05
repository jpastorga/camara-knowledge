import type { useCatalog } from "./use-catalog";
import type { useChat } from "./use-chat";
import type { useLabComparison } from "./use-lab-comparison";
import type { View } from "./types";
export type WorkspaceModel = ReturnType<typeof useCatalog> &
  ReturnType<typeof useChat> &
  ReturnType<typeof useLabComparison> & {
    busy: boolean;
    email: string;
    navigate: (view: View) => void;
    logout: () => Promise<void>;
    view: View;
  };
