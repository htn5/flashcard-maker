import { useEffect, useRef, useState } from "react";
import type { Page } from "react-pdf";

import { convertToPdf } from "../lib/api";

export type PageProxy = Parameters<
  NonNullable<React.ComponentProps<typeof Page>["onLoadSuccess"]>
>[0];

// Wide enough for OCR to read small print, small enough to upload quickly.
const OCR_IMAGE_WIDTH = 2000;

const NO_PAGES: Record<number, File> = {};

/** Draws a page (annotations and shapes included) to a PNG for OCR. */
async function renderPageToPng(page: PageProxy): Promise<Blob> {
  const baseWidth = page.getViewport({ scale: 1 }).width;
  const viewport = page.getViewport({ scale: OCR_IMAGE_WIDTH / baseWidth });

  const canvas = document.createElement("canvas");
  canvas.width = Math.floor(viewport.width);
  canvas.height = Math.floor(viewport.height);

  await page.render({ canvas, viewport }).promise;

  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) =>
        blob ? resolve(blob) : reject(new Error("Could not capture the page.")),
      "image/png"
    );
  });
}

/**
 * Per-page OCR for text the PDF has no real text for: text turned into
 * shapes or images, annotation text boxes, or fonts that do not map to
 * characters. The scanned page replaces the original until reverted.
 */
export function usePageOcr(
  file: File | null,
  onError: (message: string) => void
) {
  // Scanned pages belong to one file; ignore them once another is opened.
  const [scanned, setScanned] = useState<{
    forFile: File | null;
    pages: Record<number, File>;
  }>({ forFile: null, pages: NO_PAGES });
  const [busyPages, setBusyPages] = useState<number[]>([]);

  const pageProxies = useRef(new Map<number, PageProxy>());
  const currentFile = useRef(file);

  useEffect(() => {
    currentFile.current = file;
    pageProxies.current.clear();
  }, [file]);

  const scannedPages = scanned.forFile === file ? scanned.pages : NO_PAGES;

  function registerPage(pageNumber: number, page: PageProxy) {
    pageProxies.current.set(pageNumber, page);
  }

  async function scan(pageNumber: number) {
    const target = file;
    const page = pageProxies.current.get(pageNumber);

    if (!target || !page || busyPages.includes(pageNumber)) return;

    setBusyPages((previous) => [...previous, pageNumber]);

    try {
      const image = await renderPageToPng(page);
      const ocrPdf = await convertToPdf(
        new File([image], "page.png", { type: "image/png" })
      );

      // The user may have opened another file while this was running.
      if (currentFile.current !== target) return;

      setScanned((previous) => ({
        forFile: target,
        pages: {
          ...(previous.forFile === target ? previous.pages : NO_PAGES),
          [pageNumber]: ocrPdf,
        },
      }));
    } catch (error) {
      if (currentFile.current === target) {
        onError(
          error instanceof Error ? error.message : "Could not scan this page."
        );
      }
    } finally {
      setBusyPages((previous) => previous.filter((n) => n !== pageNumber));
    }
  }

  function revert(pageNumber: number) {
    setScanned((previous) => {
      if (previous.forFile !== file) return previous;

      const pages = { ...previous.pages };
      delete pages[pageNumber];

      return { ...previous, pages };
    });
  }

  return { scannedPages, busyPages, registerPage, scan, revert };
}
