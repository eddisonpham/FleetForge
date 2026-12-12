---
name: ff-ui-design
description: Use when building or restyling the FleetForge viewer. Gives the design references, the token set, the layout and performance rules, and a vision check that looks at real screenshots before anything is called done.
---

# ff-ui-design: a fast, familiar control-room UI

The viewer is a tool, not a landing page. It must feel like the dashboards people already know,
render at 60 fps while a session runs, and never show a number or a box that the simulation did
not produce.

## 1. Design references (copy the pattern, not the pixels)

| Reference | What to take |
| --- | --- |
| Linear (linear.app) | 12 px type scale, quiet borders, one accent colour, panels with 10 px radius |
| Vercel dashboards | flat cards on a tinted page, uppercase micro labels, numeric columns right-aligned |
| Stripe dashboard | metric grid with a term/detail pair, tabular numerals, colour only for state |
| Raycast / Arc settings | one primary action per panel, pills for status, no shadows on text |
| Factorio UI (game) | dense information, legend chips, state colour per entity family |

Rules: light theme, one accent (`--accent`), one radius family, no gradients in panels, no
decorative icons inside text, and colour means state — never decoration.

## 2. Tokens (frontend/src/styles.css)

- Colours: `--bg #f6f7f9`, `--card #ffffff`, `--line #e4e7ec`, `--ink #101828`, `--muted #667085`,
  `--accent #2563eb`, `--green #067647`, `--red #d92d20`.
- Type: 13 px base, 18 px page title, 10.5 px uppercase labels, `--mono` for numbers.
- Spacing: 12 px grid gap, 14 px panel padding, 10 px radius.
- Entity colours are part of the data contract: wood `#b07a52`, metal `#8fa3b8`, plastic `#7fb79a`,
  product `#d2ab52`, shelf stock `#ff7b9c`, van `#2f6fd4`. Use the same hex in the legend and the
  scene (`frontend/src/scene/palette.ts`).

## 3. Layout

- `#app` grid: topbar, stage, lower panels, status bar. The stage never scrolls; the rail scrolls.
- Stage overlay holds the tick readout and the legend. Nothing else floats over the canvas.
- The metrics panel leads with the business numbers (shelf stock, products, shipments, profit,
  revenue, cost) and then the raw counters.
- Every panel has one head line and one status pill. No panel without a label.

## 4. Speed

- The scene renders from one decoded state per frame. Interpolate between the previous and the
  current frame with `alpha`; never rebuild geometry per tick.
- Reuse meshes (`boxMeshes`, `boxPool`, `deliveredMeshes`). Create material per colour once and
  cache it.
- DOM panels update on frame arrival only, with `replaceChildren`, not innerHTML.
- Keep the bundle under 600 kB; the viewer is served from the package, not a CDN.

## 5. Vision check (required before you call a UI change done)

A change you did not look at is not verified.

```bash
nohup uv run fleetforge serve > work/server.log 2>&1 &
uv run python work/shot.py work/shot.png     # idle, drawer, playing and full run
uv run python work/zoom.py                   # brand, shelf close-up, metrics panel
```

Then read the PNGs with the image reader and check, in this order:

1. Nothing is clipped: topbar, rail, status bar, metrics (no scrollbars over content).
2. Every panel has its head and its numbers; no `—` in a live session.
3. The legend matches the scene colours.
4. Boxes rest on a cell or a shelf deck, never in mid-air; products leave with the van.
5. Console is clean (`console errors: []` in the script output).
6. Text contrast is readable at 100% zoom; numbers use the mono face.

Record in the report what you saw. If you cannot take the screenshots (no browser), say the UI
change is unverified.
