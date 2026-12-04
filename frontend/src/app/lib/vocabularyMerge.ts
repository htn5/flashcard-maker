import type { VocabularyItem } from "../types";
import { duplicateKey } from "./selectionParsing";

export type MergeResult = {
  items: VocabularyItem[];
  /** Cards added to the list. */
  added: number;
  /** Duplicates of an existing card that filled in its missing English. */
  filledIn: number;
  /** Duplicates of an existing card that were ignored. */
  skipped: number;
};

/**
 * Adds newly processed cards to a list that is already being reviewed.
 *
 * The existing list is never reordered or overwritten, since the user may
 * have edited it. A card for a term already in the list is not added again;
 * the only thing it may do is supply an English translation to a card that
 * has none.
 */
export function mergeVocabulary(
  existing: VocabularyItem[],
  incoming: VocabularyItem[]
): MergeResult {
  const items = [...existing];
  const positionByKey = new Map<string, number>();

  items.forEach((item, position) => {
    const key = duplicateKey(item.vietnamese);

    // Blank cards (added with Tab) have no term to compare yet.
    if (key && !positionByKey.has(key)) positionByKey.set(key, position);
  });

  let added = 0;
  let filledIn = 0;
  let skipped = 0;

  for (const item of incoming) {
    const key = duplicateKey(item.vietnamese);

    if (!key) continue;

    const position = positionByKey.get(key);

    if (position === undefined) {
      positionByKey.set(key, items.length);
      items.push(item);
      added += 1;
      continue;
    }

    const current = items[position];

    if (!current.english?.trim() && item.english?.trim()) {
      items[position] = {
        ...current,
        english: item.english,
        part_of_speech: item.part_of_speech ?? current.part_of_speech,
        translation_status: item.translation_status,
        translated_from: current.vietnamese,
      };
      filledIn += 1;
    } else {
      skipped += 1;
    }
  }

  return { items, added, filledIn, skipped };
}
