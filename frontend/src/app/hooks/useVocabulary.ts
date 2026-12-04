import { useState } from "react";

import type { VocabularyItem } from "../types";

/** The reviewed vocabulary returned by the backend, editable row by row. */
export function useVocabulary() {
  const [items, setItems] = useState<VocabularyItem[]>([]);

  function update(id: string, changes: Partial<VocabularyItem>) {
    setItems((previous) =>
      previous.map((item) =>
        item.id === id ? { ...item, ...changes } : item
      )
    );
  }

  function remove(id: string) {
    setItems((previous) => previous.filter((item) => item.id !== id));
  }

  function clear() {
    setItems([]);
  }

  return { items, setItems, update, remove, clear };
}
