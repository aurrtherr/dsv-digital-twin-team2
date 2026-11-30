# Dymos brand assets (draft)

| Location | What it holds |
|---|---|
| `frontend/src/assets/brand/logo/` | Ring mark SVGs: light, dark, ink, white. `small` = heavier rings for use under 32 px. |
| `frontend/src/assets/brand/icons/` | 20 outline icons, including four chevrons. `ink/` is drawn through a mask in the current text colour; `status-light/` and `status-dark/` are coloured. |
| `frontend/src/assets/brand/mascot/` | Pallet pal: standing, empty and carrying poses, light and dark. |
| `frontend/src/assets/brand/scenes/` | Empty-state, onboarding and not-found scenes (light version only). |
| `frontend/public/` | `favicon.svg`, `favicon.ico`, PNG sizes, Apple touch icon, app icons. |
| `frontend/src/tokens.css` | Colour and font tokens (light on `:root`, dark on `[data-theme="dark"]`), loaded by `styles.css`. Brand file of 1 Dec 2026 plus the tokens added by the product owner the same day (`--header`, `--surface-2`, `--late-bg`, `--due-bg`, `--ok-bg`). |

Owner: aurrtherr (F15, product owner).

## Rules

- Status = icon + label + colour (never colour alone).
- Pallet pal only on empty states (`empty` pose), onboarding or help (`carry` pose) and the backend-not-connected page (not-found scene). Never in alerts, pop-up errors, late or at-risk orders, tables, charts or status chips.
- The header is `--header` (#004AAD) in both themes, with the white mark and a `--focus-on-navy` (gold) focus ring.
- Fonts: Lexend (headings, numbers) and DM Sans (body), from Google Fonts. IDs and times use `--font-mono`.

## Components for screens (`frontend/src/components/common.tsx`)

| Component | Use |
|---|---|
| `<Icon n="warn" />` | Outline icon in the text colour. 24 px base, never below 16 px. |
| `<StatusIcon s="ok" />` | Coloured status icon (ok, action, warn, pending, low-confidence) for the current theme. Always next to a text label. |
| `<Empty>` / `<Empty card>` | Empty-state line or dashed box with Pallet pal. |
| `<Pal pose="carry" />` | Pallet pal for onboarding or help. |
| `<Scene n="not-found" />` | Full-page scenes. |

## How the tokens map into `styles.css`

`styles.css` points the app's existing names at the brand tokens, so screens and backend colours such as `var(--late)` keep working.

| Brand token | App variable |
|---|---|
| `--canvas` | `--bg` |
| `--text` / `--text-2` | `--ink` / `--muted` |
| `--primary` / `--primary-soft` | `--accent` / `--accent-soft`, and `--bar` |
| `--action` / `--warn-text` | `--late` / `--due` |
| `--late-bg` / `--due-bg` / `--ok-bg` | `--late-soft` / `--due-soft` / `--ok-soft` |
| `--border` | `--line` |
| `--header` | `--navy` (header, primary buttons, selected chips, toast) |
| `--highlight` | `--gold` |
| `--font-heading` / `--font-mono` | `--font-head` / `--font-id` |

Used directly: `--surface`, `--surface-2`, `--ok`, `--control-border`, `--focus-on-navy`, `--font-body`. In the file but not used yet: `--text-3`, `--outbound`, `--pending`, `--low-confidence`. Not covered by tokens and kept as they were: `--on-navy-muted` (#B9C6DE, 4.72:1 on the header), `--on-gold`, `--bar-2`, shadows. Dark values are still proposals to check on real screens.

## Not included in the brand pack

- Lockup SVGs: the wordmark is live Lexend text, so the app uses the mark plus HTML text.
- Dark versions of the scenes.
