# wordplay

WordPlay is a free, email-only daily wordplay service. One approved pun, wordplay, or joke is sent to all subscribers at 7:00 AM Pacific.

## Project structure (planned)

- `data/jokes.json`: approved and pending content with stable IDs.
- `data/rotation-state.json`: daily selection history and rotation state.
- `schemas/`: validation schemas for content and rotation state.
- `admin/`: local joke management interface (single, bulk, and image imports; review before publish).
- `.github/workflows/`: scheduled delivery and monitoring.

## Delivery

Buttondown is the provisional free email provider. GitHub Actions will select and schedule one shared daily email. Subscribers and their email addresses remain in Buttondown, not in this repository.

## Rules

- Operating cost must remain $0.
- No public joke archive or subscriber list.
- Review and approve every imported item before publishing.
- Detect exact and substantially similar entries.
- Do not repeat an item until the current rotation is exhausted; then reshuffle.
- Alert when seven or fewer unsent items remain.
- Keep credentials in protected secrets, never in committed files.

## Status

Development: Step 1, repository and data structures. No live delivery configured.

The public subscription page will be hosted separately on `kchorst.github.io`.
