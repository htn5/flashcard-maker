# Flashcard Maker

Turn Vietnamese vocabulary from documents into Anki flashcards. Open a
document, select the words you want to learn, review the English
translations, and add them to your Anki decks.

- **Backend:** FastAPI (Python), in `backend/`
- **Frontend:** Next.js + React, in `frontend/`
- Translation runs **locally** with an offline Vietnamese→English model. No
  API keys and no data sent to a third party.

## Features

- **Open PDFs, Word files and images** by choosing or dragging them in.
  Images and pages with unselectable text are read with OCR (**Scan text**).
- **Select vocabulary** in the document. It collects in a sidebar where you can
  edit, delete (click or Shift-click, then Delete) and undo/redo
  (Cmd/Ctrl+Z). Selections stay when you open another document.
- **Process selections** translates the terms and adds part-of-speech labels.
  Only new selections are processed, and duplicates are merged.
- **Review and edit cards:** fix a typo and press Enter (or ↻) to translate
  again, press Tab in an English box to add a blank card, and Delete to remove
  cards.
- **Export to Anki:** add cards to an existing deck (or a new one). Terms
  already in Anki aren't duplicated, and their English is updated if it changed.
- **Optional Chrome bookmark** that starts everything and shuts it down when
  you close the tab. See [Chrome bookmark launcher](#chrome-bookmark-launcher).

## Disk space

About **5 GB** in total to run everything. The project's own code is about
2 MB.

| Piece | Size |
| --- | --- |
| Python packages (`.venv`) | 2.6 GB |
| &emsp;`tensorflow` (runs the translation model) | &emsp; 1.1 GB |
| &emsp;`torch` (needed by `underthesea`) | &emsp; 550 MB |
| &emsp;`cv2` / OpenCV (pulled in by another package) | &emsp; 174 MB |
| Frontend packages (`node_modules`) | 550 MB |
| Translation model (`models/vi-en`) | about 280 MB |
| LibreOffice (optional, Word files) | 820 MB |
| Anki (optional, export) | 700 MB |
| Node.js, uv and a Python runtime | about 150 MB |
| Tesseract (OCR) | under 100 MB (estimate) |

Skipping LibreOffice and Anki saves about 1.5 GB (you lose Word support and
Anki export). The package managers also keep download caches (uv about
3 GB, pnpm about 300 MB). These can be deleted to free space.

## Setting up on a new machine (macOS)

These steps take you from a fresh clone to a running app. The first run
downloads a model of roughly 300 MB, so allow a few minutes.

### 1. Install the tools

| Tool | What it's for | Install |
| --- | --- | --- |
| [Homebrew](https://brew.sh) | installs the rest | see brew.sh |
| `uv` | Python packages and versions | `brew install uv` |
| Node.js 20+ and `pnpm` | the frontend | `brew install node pnpm` |
| Tesseract + Vietnamese data | OCR for images and Scan text | `brew install tesseract tesseract-lang` |
| LibreOffice | converting Word files | `brew install --cask libreoffice` |
| [Anki](https://apps.ankiweb.net) | flashcards (optional, for export) | download from ankiweb.net |

Without Tesseract, images and Scan text won't work. Without LibreOffice,
Word files won't convert. PDFs and everything else still work.

To check that Tesseract has Vietnamese:

```bash
tesseract --list-langs   # should include "vie"
```

### 2. Get the code

```bash
git clone https://github.com/htn5/flashcard-maker.git flashcard-maker
cd flashcard-maker
```

### 3. Install the backend

```bash
uv sync
```

This creates `.venv/` and installs everything from `pyproject.toml`. It
installs the Python version the project needs, so you don't need to manage
Python yourself.

### 4. Download the translation model

The model isn't stored in git. Download it once:

```bash
uv run python backend/download_translation_model.py
```

It's saved to `models/vi-en/`. To keep it somewhere else, set
`TRANSLATION_MODEL_PATH` in a `.env` file in the project root.

### 5. Install the frontend

```bash
cd frontend
pnpm install
cd ..
```

### 6. Set up Anki (optional, only needed to export)

1. Open Anki. If you sync, sign in to AnkiWeb there (Tools → Preferences →
   Syncing, or the Sync button).
2. **Tools → Add-ons → Get Add-ons…**, enter the code **`2055492159`**
   (AnkiConnect), and restart Anki.
3. **Tools → Add-ons →** select AnkiConnect **→ Config**. Add the address the
   app runs at to `webCorsOriginList`, then restart Anki:

   ```json
   "webCorsOriginList": ["http://localhost", "http://localhost:3000"]
   ```

4. Keep Anki open whenever you export. The first time you press
   **Connect to Anki** in the app, Anki asks you to allow the site. Click
   **Yes**.

### 7. Run it

```bash
./dev.sh
```

That opens Anki, starts the backend and frontend, and opens
<http://localhost:3000> in your browser. The first start takes longer
because the translation model has to load. Press **Ctrl+C** in the terminal
to stop both servers.

If `./dev.sh` says "permission denied", run `chmod +x dev.sh` once.

## Running locally (day to day)

**Everything at once**

```bash
./dev.sh
```

**Tests and checks**

```bash
uv run pytest                          # backend tests
cd frontend && npx tsc --noEmit        # type check
cd frontend && npx eslint src          # lint
```

The backend's interactive API docs are at <http://localhost:8000/docs>.

## Chrome bookmark launcher

Chrome can't run scripts from a bookmark, so a tiny helper runs in the
background and the bookmark talks to it.

```bash
./launcher/install.sh
```

Then bookmark **<http://127.0.0.1:8799/start>**.

- Clicking the bookmark starts Anki and both servers, then opens the app.
- When you close the last app tab, the servers stop and Anki quits (after
  about 8 seconds, so reloading the page doesn't shut anything down). Export
  your cards first, because the review list isn't saved.
- The helper starts at login. Remove it with `./launcher/uninstall.sh`.

The launcher only controls an app that **it** started. If you started the app
with `./dev.sh` in a terminal, closing the tab won't stop it. Stop it with
Ctrl+C.

On a new machine, run `./launcher/install.sh` after finishing the setup above.

## Configuration

All optional. Put them in a `.env` file in the project root (backend) or in
`frontend/.env.local` (frontend).

**Backend**

| Variable | Default | Meaning |
| --- | --- | --- |
| `CORS_ORIGINS` | `http://localhost:3000` | Allowed frontend addresses, comma-separated. Set this when hosting. |
| `TRANSLATION_MODEL_PATH` | `./models/vi-en` | Where the translation model lives. |
| `MAX_UPLOAD_MB` | `20` | Largest file you can open. |
| `CONVERSION_TIMEOUT_SECONDS` | `60` | Time limit for converting one file. |
| `CONVERSION_CONCURRENCY` | `2` | How many files convert at once. |
| `OCR_LANGUAGES` | `vie+eng` | Languages Tesseract reads. |
| `TESSERACT_PATH`, `SOFFICE_PATH` | auto-detected | Set these if the tools aren't on your `PATH`. |

**Frontend**

| Variable | Default | Meaning |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Where the backend is. |
| `NEXT_PUBLIC_ANKI_CONNECT_URL` | `http://127.0.0.1:8765` | Where AnkiConnect is. |
| `NEXT_PUBLIC_LAUNCHER_URL` | `http://127.0.0.1:8799` | Where the bookmark launcher is. |