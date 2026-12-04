import { useState } from "react";

import {
  AnkiError,
  connectToAnki,
  exportToDeck,
  listDecks,
  type ExportResult,
} from "../lib/anki";
import type { VocabularyItem } from "../types";

export type AnkiStatus = "disconnected" | "connecting" | "connected";

export function useAnki() {
  const [status, setStatus] = useState<AnkiStatus>("disconnected");
  const [decks, setDecks] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [isExporting, setIsExporting] = useState(false);
  const [result, setResult] = useState<ExportResult | null>(null);

  function describe(caught: unknown) {
    return caught instanceof AnkiError
      ? caught.message
      : "Something went wrong talking to Anki.";
  }

  async function connect() {
    setStatus("connecting");
    setError("");

    try {
      setDecks(await connectToAnki());
      setStatus("connected");
    } catch (caught) {
      setError(describe(caught));
      setStatus("disconnected");
    }
  }

  async function refreshDecks() {
    try {
      setDecks(await listDecks());
    } catch (caught) {
      setError(describe(caught));
      setStatus("disconnected");
    }
  }

  async function exportCards(deck: string, items: VocabularyItem[]) {
    setIsExporting(true);
    setError("");
    setResult(null);

    try {
      setResult(await exportToDeck(deck, items));
      // The deck may be new: show it in the list.
      await refreshDecks();
    } catch (caught) {
      setError(describe(caught));
    } finally {
      setIsExporting(false);
    }
  }

  return {
    status,
    decks,
    error,
    result,
    isExporting,
    connect,
    refreshDecks,
    exportCards,
  };
}
