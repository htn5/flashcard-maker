// Keyboard shortcuts must not fire while the user is typing.
export function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;

  return (
    target.tagName === "INPUT" ||
    target.tagName === "TEXTAREA" ||
    target.tagName === "SELECT" ||
    target.isContentEditable
  );
}

/**
 * Call from a row's onMouseDown. A Shift/Ctrl/Cmd-click is meant to select
 * the row, not to place a cursor in one of its text boxes or start a text
 * selection. This cancels the default (focus + text selection) and drops
 * focus from any box that has it, so Delete then removes rows instead of
 * editing text.
 */
export function selectInsteadOfEdit(event: React.MouseEvent<HTMLElement>) {
  if (!(event.shiftKey || event.ctrlKey || event.metaKey)) return;

  event.preventDefault();

  if (document.activeElement instanceof HTMLElement) {
    document.activeElement.blur();
  }
}
