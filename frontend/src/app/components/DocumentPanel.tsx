import { useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";

import { useElementWidth } from "../hooks/useElementWidth";
import type { PageProxy } from "../hooks/usePageOcr";
import { SUPPORTED_FORMATS_LABEL } from "../lib/files";

pdfjs.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";

// Pages are as wide as the panel allows, up to this size.
const MAX_PAGE_WIDTH = 1000;

type Props = {
  file: File | null;
  numPages: number;
  /** Pages replaced by an OCR scan, keyed by page number. */
  scannedPages: Record<number, File>;
  busyPages: number[];
  onLoadSuccess: (numPages: number) => void;
  onLoadError: (message: string) => void;
  onTextSelected: () => void;
  onPageLoad: (pageNumber: number, page: PageProxy) => void;
  onScanPage: (pageNumber: number) => void;
  onRevertPage: (pageNumber: number) => void;
};

export default function DocumentPanel({
  file,
  numPages,
  scannedPages,
  busyPages,
  onLoadSuccess,
  onLoadError,
  onTextSelected,
  onPageLoad,
  onScanPage,
  onRevertPage,
}: Props) {
  const [container, setContainer] = useState<HTMLDivElement | null>(null);
  const containerWidth = useElementWidth(container);

  // Fit the whole page width inside the panel so nothing is clipped.
  // Before the first measurement, fall back to the maximum.
  const pageWidth =
    containerWidth > 0
      ? Math.min(containerWidth, MAX_PAGE_WIDTH)
      : MAX_PAGE_WIDTH;

  return (
    <section className="document-panel">
      <div className="panel-heading">
        <h2>Document</h2>
        {file && <span>{numPages} pages</span>}
      </div>

      {file && (
        <p className="document-hint">
          Can&apos;t select some text (colored, stylized or added with a PDF
          editor)? Use <strong>Scan text</strong> on that page.
        </p>
      )}

      {!file ? (
        <div className="empty-document">
          <p>
            Choose or drop a {SUPPORTED_FORMATS_LABEL} to get started.
          </p>
        </div>
      ) : (
        <div
          className="pdf-container"
          ref={setContainer}
          onMouseUp={onTextSelected}
        >
          <Document
            file={file}
            onLoadSuccess={({ numPages }) => onLoadSuccess(numPages)}
            onLoadError={(error) => onLoadError(error.message)}
            loading={<p>Loading PDF...</p>}
          >
            {Array.from({ length: numPages }, (_, index) => {
              const pageNumber = index + 1;
              const scannedFile = scannedPages[pageNumber];
              const isBusy = busyPages.includes(pageNumber);

              return (
                // data-source-page keeps the real page number even when
                // the page shown is a one-page scan.
                <div
                  className="pdf-page"
                  key={pageNumber}
                  data-source-page={pageNumber}
                >
                  <div className="pdf-page-frame">
                    {scannedFile ? (
                      <Document
                        file={scannedFile}
                        loading={<p>Loading scan...</p>}
                      >
                        <Page
                          pageNumber={1}
                          width={pageWidth}
                          renderTextLayer={true}
                          renderAnnotationLayer={false}
                        />
                      </Document>
                    ) : (
                      <Page
                        pageNumber={pageNumber}
                        width={pageWidth}
                        renderTextLayer={true}
                        renderAnnotationLayer={false}
                        onLoadSuccess={(page) => onPageLoad(pageNumber, page)}
                      />
                    )}

                    <button
                      type="button"
                      className="scan-button"
                      disabled={isBusy}
                      onClick={() =>
                        scannedFile
                          ? onRevertPage(pageNumber)
                          : onScanPage(pageNumber)
                      }
                    >
                      {isBusy
                        ? "Scanning..."
                        : scannedFile
                          ? "Use original text"
                          : "Scan text"}
                    </button>
                  </div>
                </div>
              );
            })}
          </Document>
        </div>
      )}
    </section>
  );
}
