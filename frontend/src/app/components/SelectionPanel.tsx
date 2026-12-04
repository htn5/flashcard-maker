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
  /** Selections that already went through Process. */
  processedIds: Set<string>;
  /** Selections still waiting to be processed. */
  pendingCount: number;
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
  processedIds,
  pendingCount,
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
                <span
                  className={`selection-page ${
                    processedIds.has(item.selection_id) ? "processed" : ""
                  }`}
                  title={
                    processedIds.has(item.selection_id)
                      ? `Processed: it is in the review list · ${item.document_name}`
                      : item.document_name
                  }
                >
                  {showDocumentNames && `${item.document_name} · `}
                  Page {item.page_number}
                  {processedIds.has(item.selection_id) && "  ✓"}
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
        disabled={pendingCount === 0 || isProcessing}
      >
        {isProcessing
          ? "Processing..."
          : pendingCount === 0
            ? "Nothing new to process"
            : processedIds.size > 0
              ? `Process ${pendingCount} new`
              : "Process selections"}
      </button>

      {notice && (
        <p className="process-notice" role="status">
          {notice}
        </p>
      )}
    </aside>
  );
}
