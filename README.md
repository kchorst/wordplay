# WordPlay

A $0-cost daily 7:00 AM Pacific email newsletter delivering jokes and wordplay via GitHub Actions and Buttondown, paired with a static landing page and a local Tkinter desktop admin tool.

## Architecture

- **Newsletter Delivery:** GitHub Actions cron workflow picks the next joke from `data/jokes.json` and sends it through the Buttondown API (`catsoftravels`).
- **Landing Page:** Static site hosted at `kchorst.github.io/wordplay/` with an auto-advancing preview carousel and Buttondown signup form.
- **Desktop Admin (`jokes_admin.py`):** Local Tkinter app for adding, editing, filtering, sorting, deduplicating, batch-OCR importing, deleting (with confirmation + quick undo), and pushing changes to Git.

## Setup

1. Install Python dependencies (`pillow`, `pytesseract`) and install [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) on your machine.
2. Add your initial jokes in `data/jokes.json`.
3. Configure repository secrets for Buttondown sending in your GitHub Actions workflow.
4. Run the desktop admin app:

```bash
python jokes_admin.py