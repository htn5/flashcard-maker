import { useRef, useState } from "react";

/**
 * Which rows of a list are highlighted: click selects one, shift-click
 * selects the range from the last click, and Ctrl/Cmd-click toggles a row.
 *
 * `orderedIds` is the list's ids in display order (needed for ranges).
 */
export function useRowHighlight(orderedIds: string[]) {
  const [highlightedIds, setHighlightedIds] = useState<Set<string>>(
    new Set()
  );
  const lastClickedIndex = useRef<number | null>(null);

  function clear() {
    setHighlightedIds(new Set());
    lastClickedIndex.current = null;
  }

  function handleClick(event: React.MouseEvent<HTMLElement>, id: string) {
    const clickedIndex = orderedIds.indexOf(id);

    if (clickedIndex === -1) return;

    if (event.shiftKey && lastClickedIndex.current !== null) {
      // Select the full range between the previous row and this one
      const start = Math.min(lastClickedIndex.current, clickedIndex);
      const end = Math.max(lastClickedIndex.current, clickedIndex);

      setHighlightedIds((previous) => {
        const next = new Set(previous);

        for (let i = start; i <= end; i++) {
          next.add(orderedIds[i]);
        }

        return next;
      });
    } else if (event.ctrlKey || event.metaKey) {
      // Ctrl/Cmd-click toggles individual rows
      setHighlightedIds((previous) => {
        const next = new Set(previous);

        if (next.has(id)) {
          next.delete(id);
        } else {
          next.add(id);
        }

        return next;
      });

      lastClickedIndex.current = clickedIndex;
    } else {
      // Regular click selects just one row
      setHighlightedIds(new Set([id]));
      lastClickedIndex.current = clickedIndex;
    }
  }

  return { highlightedIds, handleClick, clear };
}
