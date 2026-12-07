export type Tone = "blue" | "slate" | "teal" | "amber" | "violet" | "rose";

export interface TutorialPoint {
  tone: Tone;
  title: string;
  text: string;
}

export interface TutorialPage {
  title: string;
  lead: string;
  points: TutorialPoint[];
  tip: string;
}

export const TUTORIAL_PAGES: TutorialPage[] = [
  {
    title: "Overview",
    lead:
      "FleetForge is a deterministic material-handling simulator. A gantry claw sorts " +
      "boxes and two AMRs deliver them to the shelf; disruptions are seeded and reproducible.",
    points: [
      {
        tone: "blue",
        title: "Real simulations",
        text: "Every example run starts an actual session. The same scenario, seeds and actions always produce the same state hashes.",
      },
      {
        tone: "teal",
        title: "A robot fleet",
        text: "Two to six autonomous mobile robots share one claw station and act together each tick.",
      },
      {
        tone: "amber",
        title: "Controlled disruptions",
        text: "Belt faults, claw faults, AMR outages, demand surges and sensor dropouts are generated from the event seed.",
      },
    ],
    tip: "Use Next or the arrow keys to page through this guide. Reopen it any time from Guide.",
  },
  {
    title: "Floor layout",
    lead:
      "The facility is a fixed 20 by 12 grid. Yellow marks where boxes enter; the shelf on the right is the delivery target.",
    points: [
      { tone: "blue", title: "Infeed buffer", text: "New boxes are admitted here, up to a capacity of six." },
      { tone: "teal", title: "Conveyors A and B", text: "Two five-slot segments carry boxes into the claw's reach. Their speed can be degraded." },
      { tone: "slate", title: "Claw station", text: "The gantry claw picks a box from belt B and transfers it to staging." },
      { tone: "amber", title: "Staging", text: "Sorted boxes wait here for an AMR, up to a capacity of two." },
      { tone: "violet", title: "Shelf", text: "Processed boxes dropped here count as delivered." },
    ],
    tip: "Each example run starts an actual session on its own plant: its own ten-cell conveyor system, fleet, station placement and placed objects, plus slat, roller, trough or panel conveyors, hopper, pallet or cart infeed, bin, pallet or rack storage, floor markings, orientation and site (yard, harbour, workshop, dock, rail or depot).",
  },
  {
    title: "Box lifecycle",
    lead:
      "Boxes arrive unprocessed. The claw turns them into processed boxes, and only processed boxes may be delivered.",
    points: [
      { tone: "blue", title: "1. Arrival", text: "A seeded draw admits a box to the infeed and increments the arrivals counter." },
      { tone: "teal", title: "2. Transport", text: "Belts advance by a permille accumulator; A hands off to B when the receiving slot is free." },
      { tone: "slate", title: "3. Transfer", text: "The claw acquires the box, holds it and releases it to staging. Here it becomes processed." },
      { tone: "amber", title: "4. Takeaway", text: "An AMR picks the box at staging and delivers it to the shelf drop cell." },
      { tone: "violet", title: "5. Delivery", text: "Delivered, dropped, rejected and blocked-move counters appear in the Metrics panel." },
    ],
    tip: "Exit counters measure boxes that leave each stage: supply, transport, transfer and takeaway.",
  },
  {
    title: "Running a session",
    lead:
      "The right-hand rail holds the run controls and session setup. Start from an example run or configure a scenario directly.",
    points: [
      { tone: "blue", title: "Play, Pause, Step", text: "Run the clock continuously, hold it, or advance exactly one tick." },
      { tone: "teal", title: "Speed", text: "From one tick per second for inspection up to thirty for a fast sweep." },
      { tone: "slate", title: "Reset and save", text: "Reset returns to tick 0 with the same seeds. Save episode writes the recording." },
      { tone: "amber", title: "Live and Replay", text: "Switch between the running session and stored episodes." },
    ],
    tip: "Advanced exposes the seed, observation level and per-agent controllers.",
  },
  {
    title: "Disruptions",
    lead:
      "Disruptions are part of the scenario, not the controller input. Agents see symptoms; the overlaid event state is privileged.",
    points: [
      { tone: "rose", title: "Event types", text: "Belt slowdown, belt jam, claw grasp failure, payload drop, AMR unavailable, demand surge and sensor dropout." },
      { tone: "amber", title: "Manual injection", text: "Choose a type, target, duration and optional severity, then inject at the current tick." },
      { tone: "blue", title: "Hidden faults", text: "Agents only receive permitted observations. Show hidden faults reveals ground truth for inspection." },
    ],
    tip: "Every event appears in the event log with its onset, duration, severity and source.",
  },
  {
    title: "Human control",
    lead:
      "Any agent can be controlled manually. Select its card in the Agents panel; the card is highlighted and a marker appears on the floor.",
    points: [
      { tone: "blue", title: "Move", text: "W A S D or the arrow keys move one cell. Space waits." },
      { tone: "teal", title: "Box handling", text: "E picks, R drops or releases. Invalid actions stay visible in the counters." },
      { tone: "slate", title: "Switch agents", text: "Tab cycles the agents you control. Select a card again to return it to its controller." },
      { tone: "amber", title: "Wait mode", text: "A manually controlled agent pauses the session until an action is sent." },
    ],
    tip: "Human actions are recorded in the event log with source YOU.",
  },
  {
    title: "Replay and verification",
    lead:
      "Saved episodes can be scrubbed frame by frame and replayed from the recorded actions.",
    points: [
      { tone: "blue", title: "Load an episode", text: "Switch to Replay, pick an episode and press Load. Drag the slider or use the arrows." },
      { tone: "teal", title: "Verify", text: "Verify replay re-runs the history and compares every state hash. A match confirms bit-exact replay." },
      { tone: "amber", title: "Counterfactual", text: "Remove one event to see the first divergence tick and the resulting stage deficit and latency." },
      { tone: "slate", title: "Programmatic access", text: "The same recordings are available through the Python API for analysis and training." },
    ],
    tip: "Replay uses the recorded action stream, so a verified episode reproduces identically on every machine.",
  },
];

export function clampPage(index: number, count: number = TUTORIAL_PAGES.length): number {
  if (!Number.isFinite(index) || count <= 0) return 0;
  return Math.max(0, Math.min(Math.round(index), count - 1));
}

export function nextPage(index: number): number {
  return clampPage(index + 1);
}

export function previousPage(index: number): number {
  return clampPage(index - 1);
}
