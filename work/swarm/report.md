# FleetForge black-box swarm report

Run: 2026-12-12 14:40:50 · 190.1s wall time

**107 passed, 0 failed, 0 skipped of 107 cases** across 9 parallel agents.

Method: every agent drives the product from outside — the installed
`fleetforge` command, the real HTTP and WebSocket server, the built
viewer in Chromium, and the documented Python API. No simulator module
is imported by an agent, and every agent boots its own isolated server.

## Plan and result per agent

| Agent | Domain | Planned | Passed | Failed | Skipped |
| --- | --- | ---: | ---: | ---: | ---: |
| backend_core | Public Python API | 13 | 13 | 0 | 0 |
| backend_cli | CLI | 15 | 15 | 0 | 0 |
| backend_api | REST API | 13 | 13 | 0 | 0 |
| backend_ws | WebSocket protocol | 12 | 12 | 0 | 0 |
| backend_record | Recording and replay | 11 | 11 | 0 | 0 |
| backend_env | PettingZoo environment | 8 | 8 | 0 | 0 |
| frontend_ui | Viewer, as a user | 19 | 19 | 0 | 0 |
| frontend_builder | Floor builder, as a user | 9 | 9 | 0 | 0 |
| frontend_resilience | Viewer resilience | 7 | 7 | 0 | 0 |

## Pipeline stage coverage

| Stage | Cases | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: |
| scenario | 3 | 3 | 0 | 0 |
| world | 2 | 2 | 0 | 0 |
| dynamics | 1 | 1 | 0 | 0 |
| observation | 4 | 4 | 0 | 0 |
| controllers | 7 | 7 | 0 | 0 |
| disruptions | 8 | 8 | 0 | 0 |
| recording | 16 | 16 | 0 | 0 |
| replay | 11 | 11 | 0 | 0 |
| cli | 5 | 5 | 0 | 0 |
| api | 15 | 15 | 0 | 0 |
| env | 8 | 8 | 0 | 0 |
| viewer | 16 | 16 | 0 | 0 |
| builder | 9 | 9 | 0 | 0 |
| native | 2 | 2 | 0 | 0 |

## Every case

| Agent | Case | Stage | Status | ms | Evidence |
| --- | --- | --- | --- | ---: | --- |
| backend_core | core-01 | scenario | pass | 143 | scenario hash is stable |
| backend_core | core-02 | observation | pass | 27 | reset returns integer observations |
| backend_core | core-03 | world | pass | 13 | two simulators stay identical |
| backend_core | core-04 | world | pass | 3 | snapshot restores state and tick |
| backend_core | core-05 | controllers | pass | 1 | action masks are legal and dense |
| backend_core | core-06 | observation | pass | 1 | privileged vector is 54 long |
| backend_core | core-07 | observation | pass | 12 | all observation levels keep shapes |
| backend_core | core-08 | disruptions | pass | 1 | ineligible injection is refused |
| backend_core | core-09 | disruptions | pass | 1 | injection starts and expires |
| backend_core | core-10 | native | pass | 9 | py and auto match, native is gated |
| backend_core | core-11 | dynamics | pass | 5 | episode truncates at the horizon |
| backend_core | core-12 | disruptions | pass | 57 | scripted faults are deterministic |
| backend_core | core-13 | controllers | pass | 97 | runner delivers with fixed_roles |
| backend_cli | cli-01 | cli | pass | 505 | scenarios lists ten presets |
| backend_cli | cli-02 | cli | pass | 574 | run --no-record finishes |
| backend_cli | cli-03 | recording | pass | 760 | run writes a complete episode |
| backend_cli | cli-04 | recording | pass | 1367 | validate accepts a fresh episode |
| backend_cli | cli-05 | replay | pass | 1401 | replay matches every tick |
| backend_cli | cli-06 | recording | pass | 814 | demo deep-validates |
| backend_cli | cli-07 | cli | pass | 489 | unknown scenario exits 2 |
| backend_cli | cli-08 | native | pass | 560 | native backend is refused with a reason |
| backend_cli | cli-09 | replay | pass | 1745 | counterfactual --all writes labels |
| backend_cli | cli-10 | replay | pass | 2460 | counterfactual single and controller mode |
| backend_cli | cli-11 | recording | pass | 1307 | export writes readable CSV |
| backend_cli | cli-12 | cli | pass | 553 | bench reports ticks per second |
| backend_cli | cli-13 | cli | pass | 630 | help lists every command |
| backend_cli | cli-14 | controllers | pass | 540 | unknown controller is rejected |
| backend_cli | cli-15 | scenario | pass | 6112 | all ten presets run headless |
| backend_api | api-01 | api | pass | 1121 | health reports version and backend |
| backend_api | api-02 | scenario | pass | 30 | all ten scenarios resolve |
| backend_api | api-03 | api | pass | 64 | session creation returns hello and frame |
| backend_api | api-04 | api | pass | 6 | status and delete follow the session |
| backend_api | api-05 | recording | pass | 92 | save writes a listable episode |
| backend_api | api-06 | api | pass | 1022 | frames paginate and cap at 1000 |
| backend_api | api-07 | recording | pass | 399 | validate shallow and deep |
| backend_api | api-08 | replay | pass | 168 | replay compares 1200 ticks |
| backend_api | api-09 | replay | pass | 653 | counterfactual modes and bad id |
| backend_api | api-10 | api | pass | 55 | custom layout round trip |
| backend_api | api-11 | api | pass | 59 | four AMR layout runs at 62 cells |
| backend_api | api-12 | api | pass | 7 | error codes are specific |
| backend_api | api-13 | api | pass | 21 | the ninth session is refused |
| backend_ws | ws-01 | api | pass | 1251 | hello and first frame |
| backend_ws | ws-02 | api | pass | 489 | play, pause and step |
| backend_ws | ws-03 | api | pass | 16 | bad speed and unknown command errors |
| backend_ws | ws-04 | controllers | pass | 840 | human wait mode stalls then ticks |
| backend_ws | ws-05 | controllers | pass | 88 | release returns the crew controller |
| backend_ws | ws-06 | api | pass | 27 | unknown agent cannot be taken |
| backend_ws | ws-07 | disruptions | pass | 26 | injection starts and shows in frames |
| backend_ws | ws-08 | disruptions | pass | 27 | ineligible and duplicate injections are refused |
| backend_ws | ws-09 | api | pass | 17 | reset restarts with new seeds |
| backend_ws | ws-10 | recording | pass | 92 | save over the socket writes an episode |
| backend_ws | ws-11 | api | pass | 3655 | the shift ends at the horizon |
| backend_ws | ws-12 | observation | pass | 16 | frame payload keeps its shape |
| backend_record | rec-01 | recording | pass | 1099 | artifacts and version stamps |
| backend_record | rec-02 | recording | pass | 1434 | validation report and deep check |
| backend_record | rec-03 | replay | pass | 1457 | replay compares every tick |
| backend_record | rec-04 | recording | pass | 767 | trajectory and agents are complete |
| backend_record | rec-05 | recording | pass | 1537 | same seed reproduces the episode |
| backend_record | rec-06 | recording | pass | 1473 | validator rejects a bad action |
| backend_record | rec-07 | replay | pass | 1363 | replay rejects a tampered state |
| backend_record | rec-08 | replay | pass | 1827 | counterfactual writes labels |
| backend_record | rec-09 | recording | pass | 1355 | export writes every table |
| backend_record | rec-10 | recording | pass | 764 | episode tables keep their columns |
| backend_record | rec-11 | recording | pass | 569 | --no-record writes no folder |
| backend_env | env-01 | env | pass | 423 | official parallel API test passes |
| backend_env | env-02 | env | pass | 1 | spaces match the spec |
| backend_env | env-03 | env | pass | 1 | infos carry masks and validity |
| backend_env | env-04 | env | pass | 4 | rewards are milli-rewards |
| backend_env | env-05 | env | pass | 6 | truncation empties the agents |
| backend_env | env-06 | env | pass | 1 | the state vector is exposed |
| backend_env | env-07 | env | pass | 11 | seeded rollouts match |
| backend_env | env-08 | env | pass | 6 | reset options override the scenario |
| frontend_ui | ui-01 | viewer | pass | 2809 | the viewer boots cleanly |
| frontend_ui | ui-02 | viewer | pass | 3356 | the guide opens, pages and closes |
| frontend_ui | ui-03 | viewer | pass | 3076 | nine example runs, escape closes |
| frontend_ui | ui-04 | viewer | pass | 3019 | start paints agents and metrics |
| frontend_ui | ui-05 | viewer | pass | 4581 | play advances and pause holds |
| frontend_ui | ui-06 | viewer | pass | 4452 | step advances one tick |
| frontend_ui | ui-07 | viewer | pass | 3697 | reset returns to tick zero |
| frontend_ui | ui-08 | viewer | pass | 5018 | 30x speed advances quickly |
| frontend_ui | ui-09 | disruptions | pass | 3586 | belt jam lands in log and timeline |
| frontend_ui | ui-10 | disruptions | pass | 12791 | all seven fault types can be injected |
| frontend_ui | ui-11 | disruptions | pass | 4890 | a duplicate fault is refused |
| frontend_ui | ui-12 | controllers | pass | 4579 | take and release a robot |
| frontend_ui | ui-13 | controllers | pass | 4831 | wait mode holds until a key |
| frontend_ui | ui-14 | viewer | pass | 3581 | typing does not move robots |
| frontend_ui | ui-15 | recording | pass | 5105 | save lists the episode for replay |
| frontend_ui | ui-16 | replay | pass | 5591 | load and scrub a recorded episode |
| frontend_ui | ui-17 | replay | pass | 5697 | verify replay from the panel |
| frontend_ui | ui-18 | replay | pass | 6070 | counterfactual runs from the panel |
| frontend_ui | ui-19 | viewer | pass | 4014 | fault overlay toggles, scene renders |
| frontend_builder | build-01 | builder | pass | 3248 | the panel opens with every tool |
| frontend_builder | build-02 | builder | pass | 3076 | the default floor is ready |
| frontend_builder | build-03 | builder | pass | 3219 | clear lists problems and blocks start |
| frontend_builder | build-04 | builder | pass | 3471 | load default restores the floor |
| frontend_builder | build-05 | builder | pass | 3986 | paint and erase a prop cell |
| frontend_builder | build-06 | builder | pass | 3456 | a lone second pickup is refused |
| frontend_builder | build-07 | builder | pass | 3908 | a paired second lane is accepted |
| frontend_builder | build-08 | builder | pass | 3225 | escape closes the builder |
| frontend_builder | build-09 | builder | pass | 4076 | a hand-built floor runs a session |
| frontend_resilience | res-01 | viewer | pass | 3585 | 1280x800 has no overflow |
| frontend_resilience | res-02 | viewer | pass | 3080 | 1920x1080 keeps every panel |
| frontend_resilience | res-03 | viewer | pass | 1118 | the served bundle is complete |
| frontend_resilience | res-04 | api | pass | 1084 | unknown routes answer predictably |
| frontend_resilience | res-05 | viewer | pass | 2514 | no build version leaks |
| frontend_resilience | res-06 | viewer | pass | 4696 | a dead server does not break the page |
| frontend_resilience | res-07 | viewer | pass | 4051 | reload mid-session reboots the app |
