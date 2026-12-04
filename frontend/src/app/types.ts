export type SelectionMode = "individual" | "bulk";

export type TextSelection = {
  selection_id: string;
  // Which opened document this came from, so selections from several
  // documents can sit in the list together.
  document_id: string;
  document_name: string;
  text: string;
  english?: string | null;
  page_number: number;
  bbox: number[];
};

export type VocabularyItem = {
  // Client-side id so React can key rows stably while they are edited/removed.
  id: string;
  vietnamese: string;
  english: string | null;
  // The Vietnamese text the English was last produced from or confirmed
  // against. When it differs from `vietnamese`, the translation is stale.
  translated_from: string;
  part_of_speech?: string | null;
  translation_status: "pending" | "needs_review" | "approved";
};
