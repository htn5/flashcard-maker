import type { SelectionMode, TextSelection } from "../types";

export type PdfSelection = {
  text: string;
  pageNumber: number;
  /** [left, top, right, bottom], each as a 0-1 fraction of the page. */
  bbox: number[];
};

/**
 * Reads the browser's current text selection if it lies inside a
 * react-pdf page. Returns null when there is nothing usable.
 */
export function readPdfSelection(): PdfSelection | null {
  const selection = window.getSelection();

  if (!selection || selection.isCollapsed) return null;

  const text = selection.toString();

  if (!text.trim()) return null;

  const range = selection.getRangeAt(0);

  const pageElement = range.startContainer.parentElement?.closest(
    ".react-pdf__Page"
  );

  if (!pageElement) return null;

  const pageNumber = Number(pageElement.getAttribute("data-page-number"));
  const pageRect = pageElement.getBoundingClientRect();
  const selectionRect = range.getBoundingClientRect();

  const bbox = [
    (selectionRect.left - pageRect.left) / pageRect.width,
    (selectionRect.top - pageRect.top) / pageRect.height,
    (selectionRect.right - pageRect.left) / pageRect.width,
    (selectionRect.bottom - pageRect.top) / pageRect.height,
  ].map((value) => Math.max(0, Math.min(1, value)));

  return { text, pageNumber, bbox };
}

/** Splits bulk-mode text into one entry per line / "><" separated part. */
export function parseBulkSelection(text: string): string[] {
  return text.split(/\r?\n/).flatMap((line) => {
    const trimmedLine = line.trim();

    if (!trimmedLine) return [];

    // Split entries separated by ><
    if (trimmedLine.includes("><")) {
      return trimmedLine
        .split("><")
        .map((entry) => entry.trim())
        .filter(Boolean);
    }

    // Keep explicit Vietnamese-English pairs together.
    return [trimmedLine];
  });
}

/**
 * Individual mode keeps the entire highlight together.
 * Bulk mode parses it into separate entries.
 */
export function entriesForMode(text: string, mode: SelectionMode): string[] {
  return mode === "bulk" ? parseBulkSelection(text) : [text.trim()];
}

/** Adds entries to the list, skipping duplicates already on the same page. */
export function appendNewSelections(
  existing: TextSelection[],
  entries: string[],
  pageNumber: number,
  bbox: number[]
): TextSelection[] {
  const knownTexts = new Set(
    existing
      .filter((item) => item.page_number === pageNumber)
      .map((item) => item.text.toLowerCase())
  );

  const added: TextSelection[] = [];

  for (const entry of entries) {
    const text = entry.trim();

    if (!text) continue;

    const key = text.toLowerCase();

    if (knownTexts.has(key)) continue;

    knownTexts.add(key);

    added.push({
      selection_id: crypto.randomUUID(),
      text,
      english: null,
      page_number: pageNumber,
      bbox,
    });
  }

  return [...existing, ...added];
}
