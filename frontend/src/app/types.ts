export type SelectionMode = "individual" | "bulk";

export type TextSelection = {
  selection_id: string;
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
  part_of_speech?: string | null;
  translation_status: "pending" | "needs_review" | "approved";
};
