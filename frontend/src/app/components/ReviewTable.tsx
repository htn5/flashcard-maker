import type { VocabularyItem } from "../types";

type Props = {
  items: VocabularyItem[];
  onChange: (id: string, changes: Partial<VocabularyItem>) => void;
  onRemove: (id: string) => void;
};

export default function ReviewTable({ items, onChange, onRemove }: Props) {
  return (
    <section className="results-panel">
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

        {items.map((item) => (
          <div className="vocabulary-row" key={item.id}>
            <div className="vocabulary-cell vietnamese-cell">
              <input
                className="vocabulary-input"
                type="text"
                value={item.vietnamese}
                onChange={(event) =>
                  onChange(item.id, { vietnamese: event.target.value })
                }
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
                  onChange(item.id, { english: event.target.value })
                }
                aria-label="English translation"
                placeholder="English translation"
              />
            </div>

            <button
              className="remove-button vocabulary-remove"
              onClick={() => onRemove(item.id)}
              aria-label={`Remove ${item.vietnamese}`}
              type="button"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}
