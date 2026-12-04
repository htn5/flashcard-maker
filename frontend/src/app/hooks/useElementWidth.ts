import { useEffect, useState } from "react";

/**
 * Tracks the content-box width of an element (excluding padding and
 * scrollbar). Returns 0 until the element has been measured.
 *
 * Pass the element through state (`ref={setElement}`) rather than a ref
 * object so this still works when the element mounts later.
 */
export function useElementWidth(element: HTMLElement | null): number {
  const [width, setWidth] = useState(0);

  useEffect(() => {
    if (!element) return;

    const observer = new ResizeObserver(([entry]) => {
      // Round down to 10px steps so dragging the window edge does not
      // re-render every PDF page on each pixel.
      setWidth(Math.floor(entry.contentRect.width / 10) * 10);
    });

    observer.observe(element);

    return () => observer.disconnect();
  }, [element]);

  return width;
}
