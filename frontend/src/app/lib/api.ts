import type { SelectionMode, TextSelection, VocabularyItem } from "../types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/**
 * Converts a Word document or image into a PDF with a selectable text
 * layer (images are OCR'd on the server).
 */
export async function convertToPdf(file: File): Promise<File> {
  const body = new FormData();
  body.append("file", file);

  const response = await fetch(`${API_URL}/api/documents/convert`, {
    method: "POST",
    body,
  });

  if (!response.ok) {
    let message = "Could not convert this file.";

    try {
      const data = await response.json();

      if (typeof data.detail === "string") message = data.detail;
    } catch {
      // Keep the generic message if the body is not JSON.
    }

    throw new Error(message);
  }

  return new File([await response.blob()], "document.pdf", {
    type: "application/pdf",
  });
}

export async function processSelections(
  selections: TextSelection[],
  selectionMode: SelectionMode,
  knownTerms: string[]
): Promise<{ items: VocabularyItem[]; alreadyKnown: number }> {
  const response = await fetch(
    `${API_URL}/api/vocabulary/process-selections`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        selections,
        selection_mode: selectionMode,
        // Terms already in the review list: the server skips translating them.
        known_terms: knownTerms,
      }),
    }
  );

  if (!response.ok) {
    throw new Error("Failed to process selections.");
  }

  const data: {
    vocabulary: Omit<VocabularyItem, "id" | "translated_from">[];
    already_known?: number;
  } = await response.json();

  return {
    items: data.vocabulary.map((item) => ({
      ...item,
      id: crypto.randomUUID(),
      translated_from: item.vietnamese,
    })),
    alreadyKnown: data.already_known ?? 0,
  };
}

export type TermTranslation = {
  english: string | null;
  part_of_speech: string | null;
  translation_status: VocabularyItem["translation_status"];
};

/** Translates one Vietnamese term again (e.g. after fixing a typo). */
export async function translateTerm(
  vietnamese: string
): Promise<TermTranslation> {
  const response = await fetch(`${API_URL}/api/vocabulary/translate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ vietnamese }),
  });

  if (!response.ok) {
    throw new Error("Could not translate that term.");
  }

  return response.json();
}
