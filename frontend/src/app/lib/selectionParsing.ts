import type { SelectionMode, TextSelection } from "../types";

export type PdfSelection = {
  text: string;
  pageNumber: number;
  /** [left, top, right, bottom], each as a 0-1 fraction of the page. */
  bbox: number[];
};

export type TextPiece = {
  text: string;
  left: number;
  right: number;
  top: number;
  bottom: number;
};

// A gap wider than this share of the text height counts as a space. Word
// spaces are about a quarter of the height; pieces of one word touch.
const SPACE_GAP = 0.15;

/**
 * Joins pieces of text (in reading order) the way they look on the page:
 * a gap on the same line becomes a space, another line starts a new line.
 *
 * The browser's own selection text glues pieces together, because a PDF
 * text layer positions every piece separately and has no space characters
 * between them ("the" + "remain" becomes "theremain").
 */
export function joinPieces(pieces: TextPiece[]): string {
  let result = "";
  let previous: TextPiece | null = null;

  for (const piece of pieces) {
    if (previous) {
      const height = Math.min(
        previous.bottom - previous.top,
        piece.bottom - piece.top
      );
      const overlap =
        Math.min(previous.bottom, piece.bottom) -
        Math.max(previous.top, piece.top);
      const sameLine = height > 0 && overlap / height > 0.5;

      if (!sameLine) {
        result += "\n";
      } else if (
        piece.left - previous.right > SPACE_GAP * height &&
        !/\s$/.test(result) &&
        !/^\s/.test(piece.text)
      ) {
        result += " ";
      }
    }

    result += piece.text;
    previous = piece;
  }

  return result;
}

/**
 * The selected text, with spaces and line breaks put back from the layout.
 * Falls back to the browser's text when the page has no text pieces.
 */
function selectedText(range: Range, fallback: string): string {
  const root =
    range.commonAncestorContainer instanceof Element
      ? range.commonAncestorContainer
      : range.commonAncestorContainer.parentElement;
  const layer = root?.closest(".react-pdf__Page__textContent");

  if (!layer) return fallback;

  const pieces: TextPiece[] = [];

  // Only the innermost spans hold text.
  for (const span of layer.querySelectorAll("span")) {
    if (span.children.length > 0 || !range.intersectsNode(span)) continue;

    // Just the part of this span that is inside the selection.
    const part = document.createRange();

    part.selectNodeContents(span);

    if (part.compareBoundaryPoints(Range.START_TO_START, range) < 0) {
      part.setStart(range.startContainer, range.startOffset);
    }

    if (part.compareBoundaryPoints(Range.END_TO_END, range) > 0) {
      part.setEnd(range.endContainer, range.endOffset);
    }

    const text = part.toString();

    if (!text) continue;

    const rect = part.getBoundingClientRect();

    pieces.push({
      text,
      left: rect.left,
      right: rect.right,
      top: rect.top,
      bottom: rect.bottom,
    });
  }

  return pieces.length > 0 ? joinPieces(pieces) : fallback;
}

/**
 * Reads the browser's current text selection if it lies inside a
 * react-pdf page. Returns null when there is nothing usable.
 */
export function readPdfSelection(): PdfSelection | null {
  const selection = window.getSelection();

  if (!selection || selection.isCollapsed) return null;

  if (!selection.toString().trim()) return null;

  const range = selection.getRangeAt(0);
  const text = selectedText(range, selection.toString());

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
