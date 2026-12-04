import type { SelectionMode } from "../types";

type Props = {
  mode: SelectionMode;
  onToggle: () => void;
};

export default function SelectionModeToggle({ mode, onToggle }: Props) {
  return (
    <div className="selection-mode-control">
      <span className={mode === "individual" ? "active-mode" : ""}>
        Individual
      </span>

      <button
        type="button"
        className={`mode-toggle ${mode === "bulk" ? "bulk-active" : ""}`}
        onClick={onToggle}
        role="switch"
        aria-checked={mode === "bulk"}
        aria-label={`Switch selection mode. Current mode: ${mode}`}
        title="Switch modes (C)"
      >
        <span className="mode-toggle-thumb" />
      </button>

      <span className={mode === "bulk" ? "active-mode" : ""}>Bulk</span>
    </div>
  );
}
