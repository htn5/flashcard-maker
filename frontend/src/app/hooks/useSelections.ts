import { useState } from "react";

import { isEditableTarget } from "../lib/dom";
import { createSelections, type SourceDocument } from "../lib/selectionParsing";
import type { TextSelection } from "../types";
import { useRowHighlight } from "./useRowHighlight";
import { useWindowKeydown } from "./useWindowKeydown";

/**
 * The list of text selections made in the PDF, plus which of them are
 * highlighted in the side panel (click / shift-click / ctrl-click, and
 * Delete/Backspace to remove the highlighted ones).
 *
 * Cmd/Ctrl+Z undoes additions, newest first; Cmd/Ctrl+Shift+Z (or Ctrl+Y)
 * redoes them. Each text highlight is one step, even when bulk mode turns
 * it into several entries. Adding something new clears the redo history.
 */
export function useSelections() {
  const [selections, setSelections] = useState<TextSelection[]>([]);
  // One entry per addition, oldest first, holding the ids it created.
  const [additions, setAdditions] = useState<string[][]>([]);
  // Additions that were undone, most recently undone last.
  const [undone, setUndone] = useState<TextSelection[][]>([]);
  const highlight = useRowHighlight(selections.map((item) => item.selection_id));

  function add(
    entries: string[],
    pageNumber: number,
    bbox: number[],
    document: SourceDocument
  ) {
    const added = createSelections(entries, pageNumber, bbox, document);

    if (added.length === 0) return;

    setSelections((previous) => [...previous, ...added]);
    setAdditions((previous) => [
      ...previous,
      added.map((item) => item.selection_id),
    ]);
    setUndone([]);
  }

  /** Removes the most recent addition. Returns false if there was none. */
  function undo(): boolean {
    const present = new Set(selections.map((item) => item.selection_id));
    let remaining = additions;

    while (remaining.length > 0) {
      const latest = remaining[remaining.length - 1];
      remaining = remaining.slice(0, -1);

      // Skip additions whose items were already removed by hand.
      const toRemove = latest.filter((id) => present.has(id));

      if (toRemove.length === 0) continue;

      const removing = new Set(toRemove);

      // Keep the removed items (as they are now, edits included) for redo.
      setUndone((previous) => [
        ...previous,
        selections.filter((item) => removing.has(item.selection_id)),
      ]);
      setSelections((previous) =>
        previous.filter((item) => !removing.has(item.selection_id))
      );
      setAdditions(remaining);
      highlight.clear();

      return true;
    }

    setAdditions(remaining);

    return false;
  }

  /** Restores the most recently undone addition. Returns false if none. */
  function redo(): boolean {
    if (undone.length === 0) return false;

    const restored = undone[undone.length - 1];

    setSelections((previous) => [...previous, ...restored]);
    setAdditions((previous) => [
      ...previous,
      restored.map((item) => item.selection_id),
    ]);
    setUndone(undone.slice(0, -1));

    return true;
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

  /** Removes the given selections, e.g. once they have been processed. */
  function removeMany(ids: Set<string>) {
    setSelections((previous) =>
      previous.filter((item) => !ids.has(item.selection_id))
    );
    highlight.clear();
  }

  useWindowKeydown((event) => {
    const key = event.key.toLowerCase();
    const modifier = (event.metaKey || event.ctrlKey) && !event.altKey;

    const isUndo = modifier && key === "z" && !event.shiftKey;
    // Cmd/Ctrl+Shift+Z everywhere, plus Ctrl+Y as used on Windows.
    const isRedo =
      modifier &&
      ((key === "z" && event.shiftKey) ||
        (key === "y" && event.ctrlKey && !event.shiftKey));

    // Inside a text field, leave these to the browser's own text undo/redo.
    if ((isUndo || isRedo) && !isEditableTarget(event.target)) {
      if (isUndo ? undo() : redo()) event.preventDefault();

      return;
    }
  });

  /** Removes every highlighted selection. */
  function removeHighlighted() {
    setSelections((previous) =>
      previous.filter(
        (item) => !highlight.highlightedIds.has(item.selection_id)
      )
    );

    highlight.clear();
  }

  return {
    selections,
    highlightedIds: highlight.highlightedIds,
    removeHighlighted,
    removeMany,
    clearHighlight: highlight.clear,
    add,
    updateText,
    remove,
    handleItemClick: highlight.handleClick,
  };
}
