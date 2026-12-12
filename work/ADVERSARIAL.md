# Adversarial test log

Date: 2026-12-12. Method: two probes against the live server.

- `work/torture_api.py` sends wrong types, malformed frames, save storms, horizon overruns,
  path traversal, and 12 session creates in a row. Output: `work/torture-before.log` and
  `work/torture-api-after.log`.
- `work/torture_ui.py` drives the viewer in headless Chrome: clicks before a session exists,
  double-clicks Start, starts a second session during play, saves three times during play,
  injects empty/zero/negative/huge values, takes control twice, spams keys, loads a replay
  twice, and shrinks the window to 390 px. Output: `work/torture-ui.log`,
  `work/torture-ui-after.log`, `work/torture-ui.json`.

Every row below is a real observation from those logs. "Before" is what the app did at the
start of this pass; "After" is what it does now, with the guard that changed it.

## Server and API

| # | How to trigger | Before | After |
| --- | --- | --- | --- |
| S1 | Save while the run is playing | The episode was written at tick 16, the session kept running to 600 and silently recorded nothing more. The user watched a run that the file does not contain. | Save pauses first, then writes; the session reports `running: false` and later frames stop at the saved tick. |
| S2 | Save 3 times in a row (button or `POST /save`) | Two or more episode folders from one session; the second had a different id because the digest moved on. | One folder per session. A repeat save returns the same episode id and broadcasts it, and writes nothing. |
| S3 | Save, then play or step | The recorder was already closed; the tick loop kept calling it. | The session is closed for edits after a save; play and step reply `finished` with "reset to run again". |
| S4 | Step past the horizon | Silent no-op. The viewer said "Advanced one tick". | Server replies `{"type":"error","code":"finished"}`. |
| S5 | Play past the horizon | Silent no-op; the viewer showed RUNNING forever. | Same `finished` error; the viewer shows FINISHED. |
| S6 | `set_speed` with text | The handler raised `ValueError` and the socket dropped with no message. | `bad_message` error reply; the socket stays open. |
| S7 | `inject_event` with `duration: "soon"` | Socket dropped. | `bad_message` error reply. |
| S8 | Malformed JSON frame | Socket dropped. | `bad_message` error reply; the next command still works. |
| S9 | A JSON array instead of an object | Uncaught `AttributeError`, socket dropped. | `bad_message` error reply. |
| S10 | `human_action` for an agent you do not control | Ignored with no reply. | `not_yours` error reply. |
| S11 | `human_action` for an unknown agent | Ignored with no reply. | `bad_agent` error reply. |
| S12 | Inject `duration: -5` | Event accepted with a negative duration. | Duration clamped to 1..600. |
| S13 | Inject `severity: 99999` | Rejected as `bad_severity` in some cases, accepted in others. | Clamped into the type's own range: 1000 for a slowdown, 5000 for a demand surge. |
| S14 | `GET /api/episodes?limit=-1` or `=999999999` | Passed straight to SQLite. | Clamped to 1..500. |
| S15 | Path traversal (`..`, `%2e%2e`, `..%2f..`) | Already refused. | Unchanged: 400 or 404. |
| S16 | 12 `POST /api/sessions` in a row | The 9th gets 409 `too many sessions (limit 8)`. Sessions from a crashed client are never freed. | Unchanged limit, but the viewer now creates one session per click, so the limit is only reachable on purpose. |
| S17 | Delete the same session twice | 404 on the second call. | Unchanged: 404, no crash. |
| S18 | Save a deleted session | 404. | Unchanged: 404. |
| S19 | Reset while playing | Paused, reset to tick 0, new recorder. | Unchanged. |

## Viewer

| # | How to trigger | Before | After |
| --- | --- | --- | --- |
| U1 | Play, Pause, Step, Reset, Save, Inject with no session | Every button was enabled. Play set the pill to RUNNING, Step said "Advanced one tick", nothing happened. | All of them are disabled; only Start stays available. |
| U2 | Double-click Start session | Two sessions created from one double click; the first leaked. | One session. Start shows "Starting…" and ignores further clicks. |
| U3 | Start session while the first run plays | Second session started, or 409 toast, with the old run lost. | A confirm asks first; the current run is only replaced after you agree. |
| U4 | Save three times during play | Three saves, two of them while the recorder ran. | Save pauses the run, writes once, then disables itself until Reset. |
| U5 | Inject with an empty / zero / negative / huge / text value | Raw values went to the server; some dropped the socket. | Values are clamped in the form (duration 1..600, severity 0..1000) and the button has a 600 ms cooldown. |
| U6 | Click an example card while a run plays | The session was replaced silently and the example drawer closed. | A confirm asks first; the drawer closes only after you agree. |
| U7 | Click an agent card with no session | The card showed "you · driving" for a session that did not exist. | Toast "Start a session first." and no state change. |
| U8 | Load a replay of a 2-robot run while a 6-robot session is live | `TypeError: Cannot read properties of undefined (reading 'carrying')`; the agent panel broke. | Only the agents in the loaded run are listed, and a missing AMR reads "not in this run". |
| U9 | Press ▶ in Live mode | Moved the live frame to a replay frame. | Ignored; replay controls need Replay mode. |
| U10 | Load a replay twice while it plays | Two timers ran, so the scrubber jumped two frames per tick. | The timer is cleared before every load; Load is disabled while it loads. |
| U11 | Click Verify or Load with nothing loaded | Toast, no crash. | Unchanged. |
| U12 | Shrink the window to 390 px | Horizontal scroll: content 438 px wide. | No horizontal page scroll (390 px). |

## Found and not fixed (logged)

- The session limit is 8 and a session lives until DELETE or 30 idle minutes. A user who kills
  the browser tab leaves a session behind; eight such tabs need a restart. The viewer sends a
  keepalive DELETE on `pagehide`, but a hard crash does not. Logged as B-016.
- The inject form accepts a severity that is legal for the type but outside the scenario's
  band (for example 1000 for a slowdown with band 300..700). The event applies at 1000. Logged
  as B-017: the form could read the band from `/api/scenarios/{name}`.
- Toasts never expire by themselves; a run of hostile clicks stacks them. Logged as B-018.
