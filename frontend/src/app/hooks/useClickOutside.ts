import { useEffect, useRef } from "react";

/**
 * Calls `onOutside` when the user presses the mouse anywhere outside the
 * referenced element. Does nothing while `enabled` is false, so no listener
 * is attached (and no state touched) when there is nothing to dismiss.
 */
export function useClickOutside(
  ref: React.RefObject<HTMLElement | null>,
  onOutside: () => void,
  enabled: boolean
) {
  const latestOnOutside = useRef(onOutside);

  useEffect(() => {
    latestOnOutside.current = onOutside;
  });

  useEffect(() => {
    if (!enabled) return;

    function handleMouseDown(event: MouseEvent) {
      const element = ref.current;

      if (
        element &&
        event.target instanceof Node &&
        !element.contains(event.target)
      ) {
        latestOnOutside.current();
      }
    }

    document.addEventListener("mousedown", handleMouseDown);

    return () => document.removeEventListener("mousedown", handleMouseDown);
  }, [ref, enabled]);
}
