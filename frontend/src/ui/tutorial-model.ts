export type Tone = "yellow" | "blue" | "mint" | "pink" | "grape" | "cream";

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
    title: "Welcome to the brick yard",
    lead:
      "FleetForge is a tiny toy factory. A claw sorts colourful boxes and two robots " +
      "carry them to the shelf — and you can watch, pause, or take the wheel.",
    points: [
      {
        tone: "yellow",
        title: "Every demo is a real run",
        text: "The cards at the top start an actual simulation, not a video. Same rules, same seeds, every time.",
      },
      {
        tone: "blue",
        title: "Three little workers",
        text: "A claw on a gantry and two AMRs (autonomous mobile robots) move every box on the floor.",
      },
      {
        tone: "pink",
        title: "Surprises are part of the job",
        text: "Belts jam, robots go offline, demand spikes. You can drop a surprise yourself at any time.",
      },
    ],
    tip: "Use the Next button or the arrow keys to flip through these pages. You can reopen this guide from How to play.",
  },
  {
    title: "Meet the floor",
    lead:
      "Everything happens on one small baseplate. Yellow is where boxes arrive, the shelf on the right is where they should end up.",
    points: [
      { tone: "yellow", title: "Infeed", text: "New boxes appear here and wait for the claw." },
      { tone: "blue", title: "Two belts", text: "Boxes ride the belts into the claw's reach. Belts jam and slow down." },
      { tone: "pink", title: "Gantry claw", text: "Picks a box, holds it, and moves it to the staging pad." },
      { tone: "mint", title: "Staging", text: "Sorted boxes wait here for a robot to pick them up." },
      { tone: "grape", title: "Shelf", text: "Robots drop finished boxes here. This is your score." },
    ],
    tip: "Cream blocks around the edge are just scenery — the colourful set changes with each demo.",
  },
  {
    title: "Follow a box",
    lead:
      "A box is raw when it arrives. The claw decides whether it needs processing before it can be delivered.",
    points: [
      { tone: "yellow", title: "1 · Arrive", text: "A new box lands on the infeed pad and counts as an arrival." },
      { tone: "blue", title: "2 · Ride", text: "The belts carry it toward the claw, one slot at a time." },
      { tone: "pink", title: "3 · Sort", text: "The claw grips, transfers and releases. Raw boxes are turned around here." },
      { tone: "mint", title: "4 · Stage", text: "The box waits on staging until a robot is free to collect it." },
      { tone: "grape", title: "5 · Deliver", text: "A robot picks it up and drops it on the shelf. Delivered +1." },
    ],
    tip: "The Scoreboard shows waiting boxes, delivered boxes, drops and rejections in plain language.",
  },
  {
    title: "Your control room",
    lead:
      "The right-hand panel runs the shift. Start with a demo, then press Play and watch the line settle into a rhythm.",
    points: [
      { tone: "yellow", title: "Play, Pause, Step", text: "Play runs the clock. Pause freezes it. Step advances exactly one tick." },
      { tone: "blue", title: "Speed", text: "From one tick per second for study, up to thirty for a fast sweep." },
      { tone: "mint", title: "Reset and Save", text: "Reset starts the same seed again. Save writes the run so you can replay it." },
      { tone: "pink", title: "Live and Replay", text: "The two tabs switch between driving the line and inspecting saved runs." },
    ],
    tip: "Fine-tune (inside Set up a run) holds the scenario, seed, robot eyes and controllers.",
  },
  {
    title: "Surprises on the line",
    lead:
      "Disruptions are generated from the scenario seed, so a run can be reproduced exactly. The coloured bars under the floor are the shift timeline.",
    points: [
      { tone: "pink", title: "What can go wrong", text: "Belt jams, slow belts, claw misses, slipped boxes, offline robots, demand surges and sensor glitches." },
      { tone: "yellow", title: "Drop one yourself", text: "Pick a type, a target, how long it lasts, then press Inject. It lands on the current tick." },
      { tone: "blue", title: "Hidden faults", text: "Robots only see symptoms. Toggle Show hidden faults to peek at the ground truth." },
    ],
    tip: "Every event lands in What happened with its onset tick, duration, severity and source.",
  },
  {
    title: "Take the wheel",
    lead:
      "Any robot can be driven by you. Click its card in the Robots panel — the card lights up and a ring appears on the floor.",
    points: [
      { tone: "yellow", title: "Move", text: "W A S D or the arrow keys move one cell. Space waits." },
      { tone: "mint", title: "Handle boxes", text: "E picks up, R drops or releases. The action grid on the card shows what is legal right now." },
      { tone: "blue", title: "Switch robots", text: "Tab cycles through the robots you control. Click a card again to hand it back to the crew." },
      { tone: "pink", title: "Wait mode", text: "When you take a robot, the line pauses for you until you act. Press Play again to keep it moving." },
    ],
    tip: "Your moves appear in the event log with a YOU tag, so you can see exactly what you changed.",
  },
  {
    title: "Replay it, prove it",
    lead:
      "Saved runs can be scrubbed frame by frame. Replay also proves that the simulation is deterministic.",
    points: [
      { tone: "yellow", title: "Load a run", text: "Switch to Replay, choose a saved run and press Load. Drag the slider or use the arrows." },
      { tone: "mint", title: "Verify", text: "Verify replay re-runs the whole history and compares every state hash. A green result means bit-exact." },
      { tone: "blue", title: "Counterfactual", text: "Remove one event and see where the run diverges, plus the stage deficit and latency it caused." },
      { tone: "pink", title: "Then build on it", text: "Every run is also available to the Python API for agents, training and analysis." },
    ],
    tip: "Replays use the same recorded actions, so the result is identical on every machine.",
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
