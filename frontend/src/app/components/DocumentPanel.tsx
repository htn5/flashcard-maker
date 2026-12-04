import { Document, Page, pdfjs } from "react-pdf";

pdfjs.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";

const PAGE_WIDTH = 700;

type Props = {
  file: File | null;
  numPages: number;
  onLoadSuccess: (numPages: number) => void;
  onLoadError: (message: string) => void;
  onTextSelected: () => void;
};

export default function DocumentPanel({
  file,
  numPages,
  onLoadSuccess,
  onLoadError,
  onTextSelected,
}: Props) {
  return (
    <section className="document-panel">
      <div className="panel-heading">
        <h2>Document</h2>
        {file && <span>{numPages} pages</span>}
      </div>

      {!file ? (
        <div className="empty-document">
          <p>Choose a PDF to get started.</p>
        </div>
      ) : (
        <div className="pdf-container" onMouseUp={onTextSelected}>
          <Document
            file={file}
            onLoadSuccess={({ numPages }) => onLoadSuccess(numPages)}
            onLoadError={(error) => onLoadError(error.message)}
            loading={<p>Loading PDF...</p>}
          >
            {Array.from({ length: numPages }, (_, index) => (
              <div className="pdf-page" key={index}>
                <Page
                  pageNumber={index + 1}
                  width={PAGE_WIDTH}
                  renderTextLayer={true}
                  renderAnnotationLayer={false}
                />
              </div>
            ))}
          </Document>
        </div>
      )}
    </section>
  );
}
