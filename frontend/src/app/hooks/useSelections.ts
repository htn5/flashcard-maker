import { useRef, useState } from "react";

import { isEditableTarget } from "../lib/dom";
import { appendNewSelections } from "../lib/selectionParsing";
import type { TextSelection } from "../types";
import { useWindowKeydown } from "./useWindowKeydown";

/**
 * The list of text selections made in the PDF, plus which of them are
 * highlighted in the side panel (click / shift-click / ctrl-click, and
 * Delete/Backspace to remove the highlighted ones).
 */
export function useSelections() {
  const [selections, setSelections] = useState<TextSelection[]>([]);
  const [highlightedIds, setHighlightedIds] = useState<Set<string>>(
    new Set()
  );
  const lastClickedIndex = useRef<number | null>(null);

  function clearHighlight() {
    setHighlightedIds(new Set());
    lastClickedIndex.current = null;
  }

  function reset() {
    setSelections([]);
    clearHighlight();
  }

  function add(entries: string[], pageNumber: number, bbox: number[]) {
    setSelections((previous) =>
      appendNewSelections(previous, entries, pageNumber, bbox)
    );
  }

  function updateText(selectionId: string, text: string) {
    setSelections((previous) =>
      previous.map((item) =>
        item.selection_id === selectionId ? { ...item, text } : item
      )
    );
  }

  function remove(selectionId: string) {
    setSelections((previous) =>
      previous.filter((item) => item.selection_id !== selectionId)
    );
  }

  function handleItemClick(
    event: React.MouseEvent<HTMLElement>,
    selectionId: string
  ) {
    const clickedIndex = selections.findIndex(
      (item) => item.selection_id === selectionId
    );

    if (clickedIndex === -1) return;

    if (event.shiftKey && lastClickedIndex.current !== null) {
      // Select the full range between the previous item and this one
      const start = Math.min(lastClickedIndex.current, clickedIndex);
      const end = Math.max(lastClickedIndex.current, clickedIndex);

      setHighlightedIds((previous) => {
        const next = new Set(previous);

        for (let i = start; i <= end; i++) {
          next.add(selections[i].selection_id);
        }

        return next;
      });
    } else if (event.ctrlKey || event.metaKey) {
      // Ctrl/Cmd-click toggles individual items
      setHighlightedIds((previous) => {
        const next = new Set(previous);

        if (next.has(selectionId)) {
          next.delete(selectionId);
        } else {
          next.add(selectionId);
        }

        return next;
      });

      lastClickedIndex.current = clickedIndex;
    } else {
      // Regular click selects just one item
      setHighlightedIds(new Set([selectionId]));
      lastClickedIndex.current = clickedIndex;
    }
  }

  useWindowKeydown((event) => {
    if (event.key !== "Delete" && event.key !== "Backspace") return;
    if (isEditableTarget(event.target)) return;
    if (highlightedIds.size === 0) return;

    event.preventDefault();

    setSelections((previous) =>
      previous.filter((item) => !highlightedIds.has(item.selection_id))
    );

    clearHighlight();
  });

  return {
    selections,
    highlightedIds,
    add,
    updateText,
    remove,
    handleItemClick,
    reset,
  };
}
