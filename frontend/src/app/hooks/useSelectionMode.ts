import { useState } from "react";

import { isEditableTarget } from "../lib/dom";
import type { SelectionMode } from "../types";
import { useWindowKeydown } from "./useWindowKeydown";

/** Individual/bulk mode state, toggled by the C key or `toggle()`. */
export function useSelectionMode(initial: SelectionMode = "bulk") {
  const [mode, setMode] = useState<SelectionMode>(initial);

  function toggle() {
    setMode((current) => (current === "individual" ? "bulk" : "individual"));
  }

  useWindowKeydown((event) => {
    if (isEditableTarget(event.target)) return;

    // Only respond to C by itself
    if (
      event.key.toLowerCase() === "c" &&
      !event.ctrlKey &&
      !event.metaKey &&
      !event.altKey
    ) {
      toggle();
    }
  });

  return { mode, toggle };
}
