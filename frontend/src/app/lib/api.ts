import type { SelectionMode, TextSelection, VocabularyItem } from "../types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function processSelections(
  selections: TextSelection[],
  selectionMode: SelectionMode
): Promise<VocabularyItem[]> {
  const response = await fetch(
    `${API_URL}/api/vocabulary/process-selections`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        selections,
        selection_mode: selectionMode,
      }),
    }
  );

  if (!response.ok) {
    throw new Error("Failed to process selections.");
  }

  const data: { vocabulary: Omit<VocabularyItem, "id">[] } =
    await response.json();

  return data.vocabulary.map((item) => ({
    ...item,
    id: crypto.randomUUID(),
  }));
}
