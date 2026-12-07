# 14. Research link

Why the MVP is shaped the way it is. This file is background; the build agent does not implement research code. It explains which design choices serve the research direction so they are not changed casually.

## 1. Direction

The research plan treats FleetForge as an instrument for one question: which properties of a disruption (cascade structure, root-cause observability, severity, compounding) predict a learned controller's failure on disruptions it was not trained on, and which training data closes the gap. The simulator is the controlled environment for that question. It is not itself the claimed contribution.

## 2. Hypotheses the instrument must be able to test

| Id | Claim in one line | MVP feature that serves it |
| --- | --- | --- |
| H1 | Composing equipment amplifies disruption cost compared with isolated stages | The fixed four-stage workflow and exit counters per stage; isolated-stage variants come after the MVP |
| H2 | Cascade structure and observability predict held-out failure beyond severity and duration | Event table with severity and duration, counterfactual labels (stage deficit, latency, cascade depth), observation levels |
| H3 | With symptom-only observations, memoryless policies fail more than recurrent ones, increasingly with propagation latency | Observation levels 0, 1, 2, a delayed and lossy level, ground-truth flags at level 0 |
| H4 | Single-disruption training does not transfer to compound disruptions | Single and compound presets, scripted and generated events, held-out combinations through seeds and bands |
| H5 | Behavior-source diversity beats dataset size offline under disruption | Action source tags, controller ids, quality-diverse controllers |
| H6 | Nominal controller rankings do not predict disrupted rankings | Several controllers, matched exogenous seeds, nominal and disrupted presets |

## 3. Design consequences honored in the MVP

- The disruption schedule is independent of the controller, so every controller faces identical disruptions under the same seeds (matched-seed comparisons).
- Root events are recorded separately from consequences; consequence labels come from counterfactual replay, not from the generator (no double counting).
- Observations carry no ground truth except at level 0 and the unit's own offline flag; this keeps the observability experiments honest.
- Every random choice is keyed, so removing one event never shifts any other draw (counterfactuals are clean).
- Event rates and severities are labeled synthetic design assumptions everywhere.
- Splits are by scenario and event configuration, never by frame (tooling arrives in release 0.3, the keys it needs are recorded now).

## 4. What the MVP does not provide for the research

Learning algorithms and the experiment grid (releases 0.2 and 0.7); isolated-stage variants for H1; dataset tooling (0.3); native controllers and batched multi-episode stepping for roughly 1.4 billion training steps (0.4; the single-episode native core ships in 0.1); a second topology to test whether findings are specific to this workflow (0.6). The research plan's claims are limited to this simulator family until these exist.

## 5. Reading list for context (not required to build)

The research specification and engineering specification this kit was derived from are the sources of record. Related benchmark work worth knowing: Robust-Gymnasium (disruption benchmark), WareRover (warehouse failure simulation), MARTA (training with faults), OG-MARL (offline multi-agent datasets). A systematic literature search is still required before any novelty claim.
