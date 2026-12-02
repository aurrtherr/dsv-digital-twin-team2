# Pallet Pal tour animations

Builds the 26 Pallet Pal animations for the guided tour (UX fix 12) into `frontend/src/assets/brand/mascot/tour/`.

```
cd frontend/scripts/pallet-pal
python build.py                          # all 26
python build.py welcome_wave idle_wait   # only these
python build.py --out <dir> [names]      # somewhere else
```

Needs Python with Pillow and Node with a local Chrome (`CHROME=/path/to/chrome` if it is not in the usual place). A full build takes about 7 minutes.

## Files

| File | What it holds |
|---|---|
| `pal.py` | Pallet Pal as a posable model. Every shape, colour and line weight is copied from `src/assets/brand/mascot/pallet-pal-*-{light,dark}.svg`; the fork is the "arm". Also the 480 × 480 canvas, scale and ground line shared by every file. |
| `props.py` | Flat props in the Dymos palette (clipboard, magnifier, signpost, clock, truck and so on). No text, letters or numbers. |
| `anims.py`, `anims2.py` | One timeline per animation (15 fps), plus its length, number of plays and what it is for. `ORDER` is the tour order. |
| `render.mjs` | Renders each SVG frame to a transparent PNG in headless Chrome. |
| `build.py` | Writes per animation and theme: `pp_<name>_<light|dark>.webp` (transparent), `.gif` (on the app background) and `.png` (held pose), then `contact_sheet.png` and `manifest.json`. Fails if a WebP is over 400 KB or a GIF over 800 KB. |

## Rules the timelines keep

- Frame 0 is the standing pose (only `welcome_wave` starts at the right edge, as it drives in); the last frame is the held pose.
- 1.5 to 3 s, played once or twice, 5 s at most in total; no flashing (`build.py` reports flashes per second).
- Same scale and ground line everywhere; props and scene items fade in, so swapping files never makes the character jump.
- Everything faces right except `point_left`.
