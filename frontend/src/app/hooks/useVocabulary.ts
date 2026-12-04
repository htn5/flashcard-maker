import { useEffect, useRef, useState } from "react";

import { translateTerm } from "../lib/api";
import { mergeVocabulary, type MergeResult } from "../lib/vocabularyMerge";
import type { VocabularyItem } from "../types";
import { useRowHighlight } from "./useRowHighlight";

/** True when the Vietnamese has been changed since it was last translated. */
export function needsTranslation(item: VocabularyItem): boolean {
  const vietnamese = item.vietnamese.trim();

  return vietnamese !== "" && vietnamese !== item.translated_from.trim();
}

/** The reviewed vocabulary returned by the backend, editable row by row. */
export function useVocabulary(onError: (message: string) => void) {
  const [items, setItems] = useState<VocabularyItem[]>([]);
  const [translatingIds, setTranslatingIds] = useState<string[]>([]);
  const highlight = useRowHighlight(items.map((item) => item.id));

  // The newest list, readable from async code that started before the user's
  // latest edits (processing can take a while).
  const latestItems = useRef(items);

  useEffect(() => {
    latestItems.current = items;
  });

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

  /**
   * Adds freshly processed cards to the end of the list without touching
   * the cards already there. Duplicates of existing terms are not added.
   */
  function addProcessed(incoming: VocabularyItem[]): MergeResult {
    const result = mergeVocabulary(latestItems.current, incoming);

    setItems(result.items);

    return result;
  }

  /** Adds an empty card right below `id`. Returns the new card's id. */
  function insertBlankAfter(id: string): string {
    const blank: VocabularyItem = {
      id: crypto.randomUUID(),
      vietnamese: "",
      english: "",
      translated_from: "",
      translation_status: "pending",
    };

    setItems((previous) => {
      const index = previous.findIndex((item) => item.id === id);

      if (index === -1) return [...previous, blank];

      return [...previous.slice(0, index + 1), blank, ...previous.slice(index + 1)];
    });

    return blank.id;
  }

  /** Translates the card's current Vietnamese again, replacing its English. */
  async function retranslate(id: string) {
    const text = items.find((item) => item.id === id)?.vietnamese.trim();

    if (!text || translatingIds.includes(id)) return;

    setTranslatingIds((previous) => [...previous, id]);

    try {
      const result = await translateTerm(text);

      if (result.english === null) {
        onError(`Could not translate "${text}".`);
        return;
      }

      // Skip the result if the user kept typing while it was in flight.
      setItems((previous) =>
        previous.map((item) =>
          item.id === id && item.vietnamese.trim() === text
            ? {
                ...item,
                english: result.english,
                part_of_speech: result.part_of_speech,
                translation_status: result.translation_status,
                translated_from: text,
              }
            : item
        )
      );
    } catch (error) {
      onError(
        error instanceof Error ? error.message : "Could not translate that term."
      );
    } finally {
      setTranslatingIds((previous) => previous.filter((n) => n !== id));
    }
  }

  /** Removes every highlighted card. */
  function removeHighlighted() {
    setItems((previous) =>
      previous.filter((item) => !highlight.highlightedIds.has(item.id))
    );

    highlight.clear();
  }

  return {
    items,
    highlightedIds: highlight.highlightedIds,
    removeHighlighted,
    handleRowClick: highlight.handleClick,
    clearHighlight: highlight.clear,
    addProcessed,
    translatingIds,
    update,
    remove,
    insertBlankAfter,
    retranslate,
  };
}
