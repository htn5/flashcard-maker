"use client";

import { useState } from "react";

import { useSelectionMode } from "../hooks/useSelectionMode";
import { useSelections } from "../hooks/useSelections";
import { useVocabulary } from "../hooks/useVocabulary";
import { processSelections } from "../lib/api";
import { entriesForMode, readPdfSelection } from "../lib/selectionParsing";
import DocumentPanel from "./DocumentPanel";
import ReviewTable from "./ReviewTable";
import SelectionPanel from "./SelectionPanel";
import UploadSection from "./UploadSection";

export default function PdfViewer() {
  const [file, setFile] = useState<File | null>(null);
  const [numPages, setNumPages] = useState(0);
  const [error, setError] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);

  const { mode, toggle: toggleMode } = useSelectionMode();
  const selections = useSelections();
  const vocabulary = useVocabulary();

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    vocabulary.clear();
    const selectedFile = event.target.files?.[0];

    if (!selectedFile) return;

    if (selectedFile.type !== "application/pdf") {
      setError("Please select a PDF file.");
      return;
    }

    setFile(selectedFile);
    selections.reset();
    setNumPages(0);
    setError("");
  }

  function handleTextSelected() {
    const picked = readPdfSelection();

    if (!picked) return;

    selections.add(
      entriesForMode(picked.text, mode),
      picked.pageNumber,
      picked.bbox
    );

    window.getSelection()?.removeAllRanges();
  }

  async function handleProcess() {
    if (selections.selections.length === 0) return;

    setIsProcessing(true);
    setError("");

    try {
      vocabulary.setItems(
        await processSelections(selections.selections, mode)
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
      <header className="workspace-header">
        <div>
          <h1>Vietnamese Flashcard Maker</h1>
          <p>Upload a document and select the vocabulary you want to learn.</p>
        </div>
      </header>

      <UploadSection
        fileName={file?.name ?? null}
        onFileChange={handleFileChange}
      />

      {error && <p className="error-message">{error}</p>}

      <div className="workspace-layout">
        <DocumentPanel
          file={file}
          numPages={numPages}
          onLoadSuccess={setNumPages}
          onLoadError={setError}
          onTextSelected={handleTextSelected}
        />

        <SelectionPanel
          selections={selections.selections}
          highlightedIds={selections.highlightedIds}
          mode={mode}
          isProcessing={isProcessing}
          onToggleMode={toggleMode}
          onItemClick={selections.handleItemClick}
          onTextChange={selections.updateText}
          onRemove={selections.remove}
          onProcess={handleProcess}
        />

        {vocabulary.items.length > 0 && (
          <ReviewTable
            items={vocabulary.items}
            onChange={vocabulary.update}
            onRemove={vocabulary.remove}
          />
        )}
      </div>
    </main>
  );
}
