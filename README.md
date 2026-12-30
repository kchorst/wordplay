# WordPlay

A joke dataset and administration toolkit (`jokes_admin.py` v1.8.6 and `admin_ui.py`) backed by `data/jokes.json` (`235` entries across categories such as *Wordplay*, *Language & Wordplay*, *General Dad Jokes & One-Liners*, *Science, Technology & Medicine*, *Food & Drink*, *Music & Musicians*, and more).

## Project Structure

* `data/jokes.json` — Main JSON dataset containing joke entries (`id`, `category`, `text`, `approved`, `send_count`, and `last_sent_date`).
* `jokes_admin.py` — Desktop administration utility (`v1.8.6`) for viewing, filtering, adding, editing, deleting, pasting/OCR-ing lines, and managing Git commits/pushes.
* `admin_ui.py` — UI module for the administration interface.
* `src/` — Application source files.

## Getting Started

1. Ensure `data/jokes.json` is valid JSON and contains no unresolved Git merge conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`).
2. Run `jokes_admin.py` from the repository root to manage entries or push updates to GitHub.

## License

This project is licensed under a PolyForm license. See [LICENSE.md](LICENSE.md) for license details.
