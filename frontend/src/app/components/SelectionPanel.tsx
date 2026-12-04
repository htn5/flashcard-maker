import type { SelectionMode, TextSelection } from "../types";
import SelectionModeToggle from "./SelectionModeToggle";

type Props = {
  selections: TextSelection[];
  highlightedIds: Set<string>;
  mode: SelectionMode;
  isProcessing: boolean;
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
  onToggleMode,
  onItemClick,
  onTextChange,
  onRemove,
  onProcess,
}: Props) {
  return (
    <aside className="selection-panel">
      <div className="panel-heading">
        <h2>Selected Vocabulary</h2>
        <SelectionModeToggle mode={mode} onToggle={onToggleMode} />
        <span>{selections.length}</span>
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
                <span className="selection-page">
                  Page {item.page_number}
                </span>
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
    </aside>
  );
}
