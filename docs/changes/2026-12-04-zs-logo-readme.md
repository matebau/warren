# Add the Warren logo to the README

- **Team member:** ZS
- **Date:** 2026-12-04
- **Commit(s):** see git log for this file
- **Orchestrator:** claude-opus-5-5, effort high

## What and why
ZS supplied the official Warren logo (a blue rounded-square app tile with a light-cyan "W"). It now heads the README. The original artwork and a cleaned 512 px transparent PNG (cropped to the tile, rounded-corner alpha mask, no surrounding glow) are in `docs/assets/`.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Crop the tile from the 1536×1024 source by measuring solid-blue row/column density, square it, apply an antialiased rounded mask, export 512 px PNG | Orchestrator (Python + Pillow) | claude-opus-5-5 | high |
| 2 | Add a centred logo header and a brand note to README.md | Orchestrator | claude-opus-5-5 | high |

## Notes for other agents
- Use `docs/assets/warren-logo.png` wherever the app or docs need the logo. Don't recolour, crop, outline or add shadows to it.
- The logo is now a brand commitment. App icons for Flet builds should be generated from `warren-logo-source.webp` or the 512 px PNG.
