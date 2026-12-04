import { useState } from "react";

import { useAnki } from "../hooks/useAnki";
import { ANKI_CONNECT_ADDON_CODE } from "../lib/anki";
import type { VocabularyItem } from "../types";

const NEW_DECK = "__new__";
const LAST_DECK_KEY = "flashcard-maker:last-deck";

type Props = {
  items: VocabularyItem[];
};

export default function AnkiExport({ items }: Props) {
  const anki = useAnki();
  const [selected, setSelected] = useState("");
  const [newDeckName, setNewDeckName] = useState("");

  const isConnected = anki.status === "connected";
  const creatingNew = selected === NEW_DECK;

  // Until the user picks one: the deck used last time, else the first deck.
  const remembered =
    typeof window === "undefined"
      ? null
      : window.localStorage.getItem(LAST_DECK_KEY);
  const fallback =
    remembered && anki.decks.includes(remembered)
      ? remembered
      : (anki.decks[0] ?? NEW_DECK);
  const choice = selected && (creatingNew || anki.decks.includes(selected))
    ? selected
    : fallback;

  const deckName = choice === NEW_DECK ? newDeckName.trim() : choice;
  const exportable = items.filter(
    (item) => item.vietnamese.trim() !== "" && (item.english ?? "").trim() !== ""
  ).length;

  async function handleExport() {
    if (!deckName) return;

    await anki.exportCards(deckName, items);
    window.localStorage.setItem(LAST_DECK_KEY, deckName);
    setSelected(deckName);
    setNewDeckName("");
  }

  return (
    <div className="anki-export">
      <div className="panel-heading">
        <h2>Export to Anki</h2>
        {isConnected && <span>Connected</span>}
      </div>

      {!isConnected ? (
        <>
          <button
            type="button"
            className="process-button"
            onClick={anki.connect}
            disabled={anki.status === "connecting"}
          >
            {anki.status === "connecting"
              ? "Connecting..."
              : "Connect to Anki"}
          </button>

          <details className="anki-setup">
            <summary>First time? Set up Anki</summary>
            <ol>
              <li>Open desktop Anki and sign in to AnkiWeb if you sync.</li>
              <li>
                Tools → Add-ons → Get Add-ons, and enter the code{" "}
                <strong>{ANKI_CONNECT_ADDON_CODE}</strong> (AnkiConnect).
                Restart Anki.
              </li>
              <li>
                Tools → Add-ons → AnkiConnect → Config, and add{" "}
                <code>{typeof window === "undefined" ? "" : window.location.origin}</code>{" "}
                to <code>webCorsOriginList</code>. Restart Anki again.
              </li>
              <li>Keep Anki open, then press Connect to Anki.</li>
            </ol>
          </details>
        </>
      ) : (
        <>
          <label className="anki-field">
            Deck
            <select
              value={choice}
              onChange={(event) => setSelected(event.target.value)}
            >
              {anki.decks.map((deck) => (
                <option key={deck} value={deck}>
                  {deck}
                </option>
              ))}
              <option value={NEW_DECK}>+ New deck...</option>
            </select>
          </label>

          {choice === NEW_DECK && (
            <input
              className="anki-new-deck"
              type="text"
              value={newDeckName}
              onChange={(event) => setNewDeckName(event.target.value)}
              placeholder="New deck name (use :: for sub-decks)"
              aria-label="New deck name"
            />
          )}

          <button
            type="button"
            className="process-button"
            onClick={handleExport}
            disabled={anki.isExporting || !deckName || exportable === 0}
          >
            {anki.isExporting
              ? "Adding..."
              : `Add ${exportable} card${exportable === 1 ? "" : "s"} to ${
                  deckName || "deck"
                }`}
          </button>
        </>
      )}

      {anki.error && <p className="anki-error">{anki.error}</p>}

      {anki.result && (
        <p className="process-notice">
          Added {anki.result.added} new card
          {anki.result.added === 1 ? "" : "s"}
          {anki.result.updated > 0 &&
            `, updated ${anki.result.updated} with a new English`}
          {anki.result.duplicates > 0 &&
            `, skipped ${anki.result.duplicates} already in Anki`}
          {anki.result.incomplete > 0 &&
            `, left out ${anki.result.incomplete} incomplete`}
          .
        </p>
      )}
    </div>
  );
}
