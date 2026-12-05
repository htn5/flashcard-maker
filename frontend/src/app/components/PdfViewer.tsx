"use client";

import { useRef, useState } from "react";

import { useFileDrop } from "../hooks/useFileDrop";
import { usePageOcr } from "../hooks/usePageOcr";
import { useSelectionMode } from "../hooks/useSelectionMode";
import { useSelections } from "../hooks/useSelections";
import { useVocabulary } from "../hooks/useVocabulary";
import { useWindowKeydown } from "../hooks/useWindowKeydown";
import { convertToPdf, processSelections } from "../lib/api";
import { isEditableTarget } from "../lib/dom";
import { isPdf, isSupportedFile, SUPPORTED_FORMATS_LABEL } from "../lib/files";
import { entriesForMode, readPdfSelection } from "../lib/selectionParsing";
import DocumentPanel from "./DocumentPanel";
import DropOverlay from "./DropOverlay";
import { useLauncherPresence } from "../hooks/useLauncherPresence";
import AnkiExport from "./AnkiExport";
import ReviewTable from "./ReviewTable";
import SelectionPanel from "./SelectionPanel";
import UploadSection from "./UploadSection";

function describeResult(added: number, alreadyInList: number): string {
  const cards = `${added} new ${added === 1 ? "card" : "cards"} added`;

  if (alreadyInList === 0) return cards;

  if (added === 0) return `Nothing new: ${alreadyInList} already in your list`;

  return `${cards}, ${alreadyInList} already in your list`;
}

export default function PdfViewer() {
  useLauncherPresence();

  // The PDF being displayed. For Word documents and images this is the
  // server-converted PDF, so `fileName` keeps the name the user chose.
  const [file, setFile] = useState<File | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  // Tags selections with the document they came from.
  const [documentId, setDocumentId] = useState<string | null>(null);
  const [isConverting, setIsConverting] = useState(false);
  // Lets a slow conversion be ignored if the user picks another file.
  const latestUpload = useRef(0);
  const [numPages, setNumPages] = useState(0);
  const [error, setError] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  // Selections that already went through Process. Only the rest are sent
  // next time, so adding words to a reviewed list stays quick.
  const [processedIds, setProcessedIds] = useState<Set<string>>(new Set());
  const [notice, setNotice] = useState("");

  const pageOcr = usePageOcr(file, setError);
  const { mode, toggle: toggleMode } = useSelectionMode();
  const selections = useSelections();
  const vocabulary = useVocabulary(setError);

  // Clicking outside a list un-highlights it, so at most one list has
  // highlighted rows at a time. Delete removes whichever that is.
  useWindowKeydown((event) => {
    if (event.key !== "Delete" && event.key !== "Backspace") return;
    if (isEditableTarget(event.target)) return;
    if (
      selections.highlightedIds.size === 0 &&
      vocabulary.highlightedIds.size === 0
    ) {
      return;
    }

    event.preventDefault();
    selections.removeHighlighted();
    vocabulary.removeHighlighted();
  });

  // Opening a document never clears the work so far, whether it was chosen
  // or dropped: selections and reviewed vocabulary carry over.
  async function openFile(selectedFile: File) {
    if (!isSupportedFile(selectedFile)) {
      setError(`Please select a ${SUPPORTED_FORMATS_LABEL} file.`);
      return;
    }

    const uploadId = ++latestUpload.current;

    setNumPages(0);
    setError("");
    setFileName(selectedFile.name);
    setDocumentId(crypto.randomUUID());

    if (isPdf(selectedFile)) {
      setIsConverting(false);
      setFile(selectedFile);
      return;
    }

    // Word documents and images become PDFs on the server.
    setFile(null);
    setIsConverting(true);

    try {
      const converted = await convertToPdf(selectedFile);

      if (uploadId === latestUpload.current) setFile(converted);
    } catch (error) {
      if (uploadId !== latestUpload.current) return;

      setFileName(null);
      setError(
        error instanceof Error ? error.message : "Could not convert this file."
      );
    } finally {
      if (uploadId === latestUpload.current) setIsConverting(false);
    }
  }

  function handleFileInput(event: React.ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0];

    // Clear the input so choosing the same file again still fires onChange.
    event.target.value = "";

    if (chosen) void openFile(chosen);
  }

  const isDraggingFile = useFileDrop(openFile);

  function handleTextSelected() {
    const picked = readPdfSelection();

    if (!picked || !documentId || !fileName) return;

    selections.add(
      entriesForMode(picked.text, mode),
      picked.pageNumber,
      picked.bbox,
      { id: documentId, name: fileName }
    );

    window.getSelection()?.removeAllRanges();
  }

  const pendingSelections = selections.selections.filter(
    (item) => !processedIds.has(item.selection_id)
  );

  async function handleProcess() {
    // Snapshot: selections made while this runs are picked up next time.
    const batch = pendingSelections;

    if (batch.length === 0) return;

    setIsProcessing(true);
    setError("");
    setNotice("");

    try {
      const knownTerms = vocabulary.items
        .map((item) => item.vietnamese)
        .filter((term) => term.trim() !== "");

      const { items, alreadyKnown } = await processSelections(
        batch,
        mode,
        knownTerms
      );

      const merged = vocabulary.addProcessed(items);

      setProcessedIds(
        (previous) =>
          new Set([...previous, ...batch.map((item) => item.selection_id)])
      );
      setNotice(
        describeResult(
          merged.added,
          alreadyKnown + merged.skipped + merged.filledIn
        )
      );
    } catch (error) {
      setError(
        error instanceof Error ? error.message : "Something went wrong."
      );
    } finally {
      setIsProcessing(false);
    }
  }

  return (
    <main className="workspace">
      {isDraggingFile && <DropOverlay />}

      <header className="workspace-header">
        <div>
          <h1>Vietnamese Flashcard Maker</h1>
          <p>Upload a document and select the vocabulary you want to learn.</p>
        </div>
      </header>

      <UploadSection
        fileName={fileName}
        isConverting={isConverting}
        onFileChange={handleFileInput}
      />

      {error && <p className="error-message">{error}</p>}

      <div className="workspace-layout">
        <DocumentPanel
          file={file}
          numPages={numPages}
          scannedPages={pageOcr.scannedPages}
          busyPages={pageOcr.busyPages}
          onLoadSuccess={setNumPages}
          onLoadError={setError}
          onTextSelected={handleTextSelected}
          onPageLoad={pageOcr.registerPage}
          onScanPage={pageOcr.scan}
          onRevertPage={pageOcr.revert}
        />

        <SelectionPanel
          selections={selections.selections}
          highlightedIds={selections.highlightedIds}
          mode={mode}
          isProcessing={isProcessing}
          onToggleMode={toggleMode}
          processedIds={processedIds}
          pendingCount={pendingSelections.length}
          notice={notice}
          onClearHighlight={selections.clearHighlight}
          onItemClick={selections.handleItemClick}
          onTextChange={selections.updateText}
          onRemove={selections.remove}
          onProcess={handleProcess}
        />

        {vocabulary.items.length > 0 && (
          <ReviewTable
            items={vocabulary.items}
            translatingIds={vocabulary.translatingIds}
            highlightedIds={vocabulary.highlightedIds}
            onClearHighlight={vocabulary.clearHighlight}
            onRowClick={vocabulary.handleRowClick}
            onChange={vocabulary.update}
            onRemove={vocabulary.remove}
            onAddBelow={vocabulary.insertBlankAfter}
            onRetranslate={vocabulary.retranslate}
          >
            <AnkiExport items={vocabulary.items} />
          </ReviewTable>
        )}
      </div>
    </main>
  );
}
