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

  // A scanned page is a one-page PDF, so prefer the page number of the
  // document page it stands in for.
  const pageNumber = Number(
    pageElement.closest("[data-source-page]")?.getAttribute("data-source-page") ??
      pageElement.getAttribute("data-page-number")
  );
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

export type SourceDocument = { id: string; name: string };

/** Entries read the same when case, spacing and Unicode form match
 *  (PDFs often store accented letters decomposed). */
export function duplicateKey(text: string): string {
  return text.normalize("NFC").replace(/\s+/g, " ").trim().toLowerCase();
}

/**
 * Builds a selection for each non-empty entry.
 *
 * Repeats are kept on purpose: whether a copy has an English pairing is
 * only known when the selections are processed, and that decides which
 * duplicate is dropped. Dropping one here could discard the paired copy.
 */
export function createSelections(
  entries: string[],
  pageNumber: number,
  bbox: number[],
  document: SourceDocument
): TextSelection[] {
  return entries
    .map((entry) => entry.trim())
    .filter(Boolean)
    .map((text) => ({
      selection_id: crypto.randomUUID(),
      document_id: document.id,
      document_name: document.name,
      text,
      english: null,
      page_number: pageNumber,
      bbox,
    }));
}
