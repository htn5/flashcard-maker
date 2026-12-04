import { useEffect, useRef, useState } from "react";

// Only react to dragged files, not text or links dragged around the page.
function hasFiles(event: DragEvent): boolean {
  return Array.from(event.dataTransfer?.types ?? []).includes("Files");
}

/**
 * Lets the user drop a file anywhere on the page. Returns whether a file
 * is currently being dragged over the window.
 *
 * Drops are handled for the whole window on purpose: a file dropped
 * outside a drop zone would otherwise make the browser navigate to it and
 * discard the user's work.
 */
export function useFileDrop(onFile: (file: File) => void): boolean {
  const [isDragging, setIsDragging] = useState(false);
  const latestOnFile = useRef(onFile);

  useEffect(() => {
    latestOnFile.current = onFile;
  });

  useEffect(() => {
    // dragenter/dragleave also fire for every child element crossed,
    // so count them instead of toggling on each event.
    let depth = 0;

    function handleDragEnter(event: DragEvent) {
      if (!hasFiles(event)) return;

      depth += 1;
      setIsDragging(true);
    }

    function handleDragLeave(event: DragEvent) {
      if (!hasFiles(event)) return;

      depth = Math.max(0, depth - 1);

      if (depth === 0) setIsDragging(false);
    }

    function handleDragOver(event: DragEvent) {
      if (!hasFiles(event)) return;

      // Required for the browser to allow a drop here.
      event.preventDefault();

      if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
    }

    function handleDrop(event: DragEvent) {
      if (!hasFiles(event)) return;

      event.preventDefault();
      depth = 0;
      setIsDragging(false);

      // One document at a time: use the first file dropped.
      const file = event.dataTransfer?.files[0];

      if (file) latestOnFile.current(file);
    }

    window.addEventListener("dragenter", handleDragEnter);
    window.addEventListener("dragleave", handleDragLeave);
    window.addEventListener("dragover", handleDragOver);
    window.addEventListener("drop", handleDrop);

    return () => {
      window.removeEventListener("dragenter", handleDragEnter);
      window.removeEventListener("dragleave", handleDragLeave);
      window.removeEventListener("dragover", handleDragOver);
      window.removeEventListener("drop", handleDrop);
    };
  }, []);

  return isDragging;
}
