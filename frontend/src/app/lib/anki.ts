/**
 * Talks to the AnkiConnect add-on that runs inside desktop Anki.
 *
 * Anki has no public web API, so "logging in" means: Anki is open on this
 * computer (signed in to AnkiWeb there, if you sync) and has the AnkiConnect
 * add-on installed. The browser calls it directly on localhost, which also
 * works when this app itself is hosted online.
 */
import type { VocabularyItem } from "../types";

const ANKI_URL =
  process.env.NEXT_PUBLIC_ANKI_CONNECT_URL ?? "http://127.0.0.1:8765";

const API_VERSION = 6;

// Our own note type, so field names never depend on the user's language
// settings (the built-in "Basic" type is renamed in other languages).
export const NOTE_TYPE = "Vietnamese Vocabulary";
const FIELDS = ["Vietnamese", "English", "Part of speech"];

export const ANKI_CONNECT_ADDON_CODE = "2055492159";

export class AnkiError extends Error {}

async function invoke<T>(
  action: string,
  params: Record<string, unknown> = {}
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(ANKI_URL, {
      method: "POST",
      body: JSON.stringify({ action, version: API_VERSION, params }),
    });
  } catch {
    throw new AnkiError(
      "Can't reach Anki. Open Anki, install the AnkiConnect add-on, and allow this site (see setup below)."
    );
  }

  const data: { result: T; error: string | string[] | null } =
    await response.json();

  if (data.error) {
    throw new AnkiError(
      Array.isArray(data.error) ? data.error.join("; ") : data.error
    );
  }

  return data.result;
}

/** Connects (Anki asks the user to allow this site the first time). */
export async function connectToAnki(): Promise<string[]> {
  const permission = await invoke<{ permission: string }>(
    "requestPermission"
  );

  if (permission.permission !== "granted") {
    throw new AnkiError("Anki did not grant access to this site.");
  }

  return listDecks();
}

export async function listDecks(): Promise<string[]> {
  const decks = await invoke<string[]>("deckNames");

  return decks.sort((a, b) => a.localeCompare(b));
}

async function ensureNoteType(): Promise<void> {
  const models = await invoke<string[]>("modelNames");

  if (models.includes(NOTE_TYPE)) return;

  await invoke("createModel", {
    modelName: NOTE_TYPE,
    inOrderFields: FIELDS,
    css: ".card { font-family: arial; font-size: 24px; text-align: center; }",
    cardTemplates: [
      {
        Name: "Vietnamese → English",
        Front: "{{Vietnamese}}<br><small>{{Part of speech}}</small>",
        Back: "{{FrontSide}}<hr id=answer>{{English}}",
      },
    ],
  });
}

export type ExportResult = {
  added: number;
  /** Already in Anki with a different English: the existing card was updated. */
  updated: number;
  /** Already in Anki exactly as it is, so left alone. */
  duplicates: number;
  /** Cards missing the Vietnamese or English side. */
  incomplete: number;
};

type NoteInfo = {
  noteId: number;
  fields: Record<string, { value: string }>;
};

// Anki search syntax treats these specially inside a quoted term.
function escapeSearch(text: string): string {
  return text.replace(/[\\"*_]/g, (character) => `\\${character}`);
}

function normalize(text: string): string {
  return text.normalize("NFC").trim().toLowerCase();
}

/**
 * For cards Anki refused as duplicates: finds the existing note with the
 * same Vietnamese and, when the English (or part of speech) differs,
 * updates it in place. Returns how many were updated.
 */
async function updateExisting(notes: ExportNote[]): Promise<number> {
  const searches = await invoke<number[][]>("multi", {
    actions: notes.map((note) => ({
      action: "findNotes",
      params: {
        query: `note:"${NOTE_TYPE}" "Vietnamese:${escapeSearch(
          note.fields.Vietnamese
        )}"`,
      },
    })),
  });

  const ids = [...new Set(searches.flat())];

  if (ids.length === 0) return 0;

  const infos = await invoke<NoteInfo[]>("notesInfo", { notes: ids });
  const byVietnamese = new Map(
    infos.map((info) => [normalize(info.fields.Vietnamese.value), info])
  );

  const updates = notes.flatMap((note) => {
    const existing = byVietnamese.get(normalize(note.fields.Vietnamese));

    if (!existing) return [];

    const unchanged =
      existing.fields.English.value.trim() === note.fields.English &&
      existing.fields["Part of speech"].value.trim() ===
        note.fields["Part of speech"];

    if (unchanged) return [];

    // Remember the new values so a repeat in the same batch is not counted.
    existing.fields.English.value = note.fields.English;
    existing.fields["Part of speech"].value = note.fields["Part of speech"];

    return [
      {
        action: "updateNoteFields",
        params: {
          note: {
            id: existing.noteId,
            fields: {
              English: note.fields.English,
              "Part of speech": note.fields["Part of speech"],
            },
          },
        },
      },
    ];
  });

  if (updates.length > 0) await invoke("multi", { actions: updates });

  return updates.length;
}

type ExportNote = {
  deckName: string;
  modelName: string;
  fields: Record<string, string>;
  options: { allowDuplicate: boolean };
  tags: string[];
};

/**
 * Adds the cards to an existing deck (or creates it if it does not exist
 * yet). A card whose Vietnamese is already in Anki is not added twice: if
 * its English changed, the existing card is updated instead.
 */
export async function exportToDeck(
  deck: string,
  items: VocabularyItem[]
): Promise<ExportResult> {
  const complete = items.filter(
    (item) => item.vietnamese.trim() !== "" && (item.english ?? "").trim() !== ""
  );
  const incomplete = items.length - complete.length;

  if (complete.length === 0) {
    return { added: 0, updated: 0, duplicates: 0, incomplete };
  }

  await ensureNoteType();
  await invoke("createDeck", { deck }); // No-op if it already exists.

  // The same Vietnamese twice in one export: the later card wins.
  const latest = new Map<string, VocabularyItem>();

  for (const item of complete) latest.set(normalize(item.vietnamese), item);

  const notes: ExportNote[] = [...latest.values()].map((item) => ({
    deckName: deck,
    modelName: NOTE_TYPE,
    fields: {
      Vietnamese: item.vietnamese.trim(),
      English: (item.english ?? "").trim(),
      "Part of speech": item.part_of_speech ?? "",
    },
    options: { allowDuplicate: false },
    tags: ["flashcard-maker"],
  }));

  // addNotes fails as a whole if any note is a duplicate, so ask first which
  // ones Anki would accept and only add those.
  const addable = await invoke<boolean[]>("canAddNotes", { notes });
  const fresh = notes.filter((_, index) => addable[index]);
  const existing = notes.filter((_, index) => !addable[index]);

  if (fresh.length > 0) await invoke("addNotes", { notes: fresh });

  const updated = existing.length > 0 ? await updateExisting(existing) : 0;

  return {
    added: fresh.length,
    updated,
    duplicates: existing.length - updated,
    incomplete,
  };
}
