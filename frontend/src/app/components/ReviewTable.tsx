import { useRef } from "react";

import { useClickOutside } from "../hooks/useClickOutside";
import { needsTranslation } from "../hooks/useVocabulary";
import { selectInsteadOfEdit } from "../lib/dom";
import type { VocabularyItem } from "../types";

type Props = {
  items: VocabularyItem[];
  translatingIds: string[];
  highlightedIds: Set<string>;
  onRowClick: (event: React.MouseEvent<HTMLElement>, id: string) => void;
  /** Un-highlights every card. */
  onClearHighlight: () => void;
  onChange: (id: string, changes: Partial<VocabularyItem>) => void;
  onRemove: (id: string) => void;
  /** Adds an empty card below the given one and returns its id. */
  onAddBelow: (id: string) => string;
  onRetranslate: (id: string) => void;
  /** Shown under the table (the Anki export). */
  children?: React.ReactNode;
};

export default function ReviewTable({
  items,
  translatingIds,
  highlightedIds,
  onRowClick,
  onClearHighlight,
  onChange,
  onRemove,
  onAddBelow,
  onRetranslate,
  children,
}: Props) {
  const panelRef = useRef<HTMLElement>(null);

  // Clicking anywhere outside this box un-highlights its cards.
  useClickOutside(panelRef, onClearHighlight, highlightedIds.size > 0);

  function handleRowClick(
    event: React.MouseEvent<HTMLElement>,
    id: string
  ) {
    // A plain click on a text box is for editing it, not for selecting the
    // card. Shift/Ctrl/Cmd-click selects even when it lands on a box.
    const isModifier = event.shiftKey || event.ctrlKey || event.metaKey;

    if (event.target instanceof HTMLInputElement && !isModifier) return;

    onRowClick(event, id);
  }

  // The card that should take focus as soon as it appears.
  const focusNewId = useRef<string | null>(null);

  function handleEnglishKeyDown(
    event: React.KeyboardEvent<HTMLInputElement>,
    id: string
  ) {
    // Tab adds a card below. Shift+Tab keeps its normal "go back" meaning,
    // and Tab while composing (Vietnamese IMEs) just confirms the text.
    if (event.key !== "Tab" || event.shiftKey || event.nativeEvent.isComposing) {
      return;
    }

    event.preventDefault();
    focusNewId.current = onAddBelow(id);
  }

  function handleVietnameseKeyDown(
    event: React.KeyboardEvent<HTMLInputElement>,
    item: VocabularyItem
  ) {
    if (event.key !== "Enter") return;

    // Vietnamese IMEs (Telex/VNI) use Enter to confirm the word being typed.
    // keyCode 229 covers browsers that report composition only this way.
    if (event.nativeEvent.isComposing || event.keyCode === 229) return;

    // Enter translates a card whose Vietnamese changed; otherwise it is a no-op.
    if (needsTranslation(item)) {
      event.preventDefault();
      onRetranslate(item.id);
    }
  }

  return (
    <section className="results-panel" ref={panelRef}>
      <div className="panel-heading">
        <h2>Review vocabulary</h2>
        <span>{items.length}</span>
      </div>

      <div className="vocabulary-table">
        <div className="vocabulary-table-header">
          <span>Vietnamese</span>
          <span>English</span>
          <span></span>
        </div>

        {items.map((item) => {
          const isTranslating = translatingIds.includes(item.id);
          const isStale = needsTranslation(item);

          return (
            <div
              className={`vocabulary-row ${
                highlightedIds.has(item.id) ? "selected" : ""
              }`}
              key={item.id}
              onMouseDown={selectInsteadOfEdit}
              onClick={(event) => handleRowClick(event, item.id)}
            >
              <div className="vocabulary-cell vietnamese-cell">
                <input
                  className="vocabulary-input"
                  type="text"
                  value={item.vietnamese}
                  ref={(element) => {
                    // Runs when a row mounts: focus a card just added by Tab.
                    if (element && focusNewId.current === item.id) {
                      focusNewId.current = null;
                      element.focus();
                    }
                  }}
                  onChange={(event) =>
                    onChange(item.id, { vietnamese: event.target.value })
                  }
                  onKeyDown={(event) => handleVietnameseKeyDown(event, item)}
                  aria-label="Vietnamese vocabulary"
                  placeholder="Vietnamese"
                />

                {item.part_of_speech && (
                  <span className="part-of-speech-badge">
                    {item.part_of_speech}
                  </span>
                )}
              </div>

              <div className="vocabulary-cell">
                <input
                  className="vocabulary-input"
                  type="text"
                  value={item.english ?? ""}
                  onChange={(event) =>
                    // Typing English yourself settles it: it is no longer
                    // "out of date" until the Vietnamese changes again.
                    onChange(item.id, {
                      english: event.target.value,
                      translated_from: item.vietnamese,
                    })
                  }
                  onKeyDown={(event) => handleEnglishKeyDown(event, item.id)}
                  aria-label="English translation"
                  placeholder="English translation"
                />

                <button
                  type="button"
                  className={`retranslate-button ${isStale ? "needed" : ""}`}
                  onClick={() => onRetranslate(item.id)}
                  disabled={isTranslating || item.vietnamese.trim() === ""}
                  aria-label={`Translate ${item.vietnamese || "this card"} again`}
                  title={
                    isStale
                      ? "The Vietnamese changed: translate it again"
                      : "Translate again (replaces the English)"
                  }
                >
                  {isTranslating ? "…" : "↻"}
                </button>
              </div>

              <button
                className="remove-button vocabulary-remove"
                onClick={() => onRemove(item.id)}
                aria-label={`Remove ${item.vietnamese || "this card"}`}
                type="button"
              >
                ×
              </button>
            </div>
          );
        })}
      </div>

      {children}
    </section>
  );
}
