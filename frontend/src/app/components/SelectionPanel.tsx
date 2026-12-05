import { useRef } from "react";

import { useClickOutside } from "../hooks/useClickOutside";
import { selectInsteadOfEdit } from "../lib/dom";
import { duplicateKey } from "../lib/selectionParsing";
import type { SelectionMode, TextSelection } from "../types";
import SelectionModeToggle from "./SelectionModeToggle";

type Props = {
  selections: TextSelection[];
  highlightedIds: Set<string>;
  mode: SelectionMode;
  isProcessing: boolean;
  /** Result of the last Process, e.g. "3 new cards added". */
  notice: string;
  /** Un-highlights every selection. */
  onClearHighlight: () => void;
  onToggleMode: () => void;
  onItemClick: (
    event: React.MouseEvent<HTMLElement>,
    selectionId: string
  ) => void;
  onTextChange: (selectionId: string, text: string) => void;
  onRemove: (selectionId: string) => void;
  onProcess: () => void;
};

export default function SelectionPanel({
  selections,
  highlightedIds,
  mode,
  isProcessing,
  notice,
  onClearHighlight,
  onToggleMode,
  onItemClick,
  onTextChange,
  onRemove,
  onProcess,
}: Props) {
  const panelRef = useRef<HTMLElement>(null);

  // Clicking anywhere outside this box un-highlights its selections.
  useClickOutside(panelRef, onClearHighlight, highlightedIds.size > 0);

  // Only name the document once selections come from more than one.
  const showDocumentNames =
    new Set(selections.map((item) => item.document_id)).size > 1;

  // Entries that appear more than once. They are merged when processed,
  // keeping the copy that has an English pairing.
  const counts = new Map<string, number>();

  for (const item of selections) {
    const key = duplicateKey(item.text);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }

  return (
    <aside className="selection-panel" ref={panelRef}>
      <div className="panel-heading">
        <h2>Selected Vocabulary</h2>
        <SelectionModeToggle mode={mode} onToggle={onToggleMode} />
      </div>

      <p className="selection-hint">
        Tip: put &quot;<strong>-</strong>&quot; between Vietnamese and English, with a space
        on each side (like <em>xin chào - hello</em>), to pair them.
      </p>

      {selections.length === 0 ? (
        <div className="empty-selections">
          <p>Your selections will appear here.</p>
        </div>
      ) : (
        <div className="selection-list">
          {selections.map((item) => (
            <div
              key={item.selection_id}
              className={`selection-item ${
                highlightedIds.has(item.selection_id) ? "selected" : ""
              }`}
              onMouseDown={selectInsteadOfEdit}
              onClick={(event) => onItemClick(event, item.selection_id)}
            >
              <div>
                <input
                  className="selection-edit-input"
                  type="text"
                  value={item.text}
                  onChange={(event) =>
                    onTextChange(item.selection_id, event.target.value)
                  }
                  aria-label="Edit selected text"
                />
                <span className="selection-page" title={item.document_name}>
                  {showDocumentNames && `${item.document_name} · `}
                  Page {item.page_number}
                </span>
                {(counts.get(duplicateKey(item.text)) ?? 0) > 1 && (
                  <span
                    className="duplicate-badge"
                    title="Selected more than once. Duplicates are merged when you process, keeping the copy that has an English pairing."
                  >
                    Duplicate
                  </span>
                )}
              </div>
              <button
                type="button"
                className="remove-button"
                onClick={() => onRemove(item.selection_id)}
                aria-label={`Remove ${item.text}`}
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}

      <button
        type="button"
        className="process-button"
        onClick={onProcess}
        disabled={selections.length === 0 || isProcessing}
      >
        {isProcessing ? "Processing..." : "Process selections"}
      </button>

      {notice && (
        <p className="process-notice" role="status">
          {notice}
        </p>
      )}
    </aside>
  );
}
