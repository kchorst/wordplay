# WordPlay

A joke dataset, static subscription page (`index.html`), and Tkinter desktop administration toolkit (`jokes_admin.py` v1.8.9 and `admin_ui.py`) for **Daily WordPlay**, backed by `data/jokes.json` (`241` entries across categories such as *Wordplay*, *Language & Wordplay*, *General Dad Jokes & One-Liners*, *Science, Technology & Medicine*, *Food & Drink*, *Music & Musicians*, and more).

## How It Works

* **Dataset Loading & Safety Checks (`data/jokes.json`):** On startup, `jokes_admin.py` loads `data/jokes.json` from the repository root and checks for empty files, syntax errors, and unresolved Git merge conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`) before rendering entries.
* **Browsing, Filtering & Editing:** The main window displays jokes in a sortable table (`#`, `Category`, `Joke`) with live text filtering, inline editing of joke text and category using Save Edit (preserves scheduling metadata and saves locally; Git Push publishes changes), adding/deleting entries, and a single-step **Undo** for deletions.
* **Bulk Import (`Paste Lines` & `OCR Upload`):**
  * **Paste Lines** opens a review dialog where you can paste multi-line text into rows.
  * **OCR Upload** extracts text lines from image files using `pillow` and `pytesseract` (requiring Tesseract OCR installed on the system).
  * In the review dialog, you can **Merge** rows together, **Split** a row, add/remove rows, check which items to import, and add them under the active category.
* **Email Subscription & `index.html`:** The public signup page (`index.html`, including views hosted via `kchorst.github.io`) provides a responsive email subscription form backed by Buttondown (`https://buttondown.com/api/emails/embed-subscribe/<slug>`), paired with rotating sample jokes and a **Next** control.
* **Static Hosting (`GitHub Pages`):** Hosted as a static web site on GitHub Pages (supporting static file serving and Service Workers) alongside your `kchorst.github.io` presence.
* **Git Sync (`Git Push`):** Clicking **Git Push** checks for an active rebase (continuing it if present), stages and commits `data/jokes.json`, temporarily stashes and restores unrelated modified tracked files if needed, pulls with rebase if a push is rejected by remote changes, and pushes to the remote branch.

## Project Structure

* `index.html` — Public subscription landing page with the Buttondown email signup form and rotating example jokes.
* `data/jokes.json` — Main JSON dataset containing joke entries (`id`, `category`, `text`, `approved`, `send_count`, and `last_sent_date`).
* `jokes_admin.py` — Desktop administration utility (`v1.8.9`) implementing the Tkinter UI, bulk/OCR review dialog, and Git push workflow.
* `admin_ui.py` — UI module for the administration interface.
* `src/` — Application source files.

## Getting Started

1. Ensure `data/jokes.json` is valid JSON and free of Git merge conflict markers.
2. Verify the Buttondown subscription form action slug in `index.html` matches your **Daily WordPlay** newsletter configuration.
3. Optionally install `pillow` and `pytesseract` (along with Tesseract OCR) if you want image OCR import.
4. Run `jokes_admin.py` from the repository root to edit entries and push changes to GitHub Pages.

## Daily scheduler maintenance (2026-12-31)

Eight incomplete legacy imports were repaired and approved after review; a redundant maps joke was removed. The workflow runs at 11:17 UTC to schedule 7 AM Pacific delivery in winter and summer. Desktop saves and pushes validate metadata. New desktop imports receive complete scheduling metadata. The scheduler accepts both a top-level joke array and a legacy object containing a `jokes` array, validates records and preserves the original format. Run `python -m unittest discover -s tests -v` and `WORDPLAY_TEST_MODE=1 python src/schedule_wordplay.py` for offline verification. Push-triggered and default manual workflows do not send email. Scheduled runs and explicitly live manual runs require the Buttondown secret. If email creation is not confirmed or a subsequent Git push fails, reconcile the Buttondown schedule before retrying; do not rerun an old failed workflow blindly. GitHub Actions use Node.js 24-compatible checkout and Python setup actions.

## License

This project is licensed under a PolyForm license. See [LICENSE.md](LICENSE.md) for license details.
