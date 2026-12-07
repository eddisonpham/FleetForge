import type { ThemeId } from "../scene/palette";

export interface DemoPreset {
  id: string;
  title: string;
  blurb: string;
  badge: string;
  scenario: string;
  seed: number;
  controllers: Record<string, string>;
  speed: number;
  theme: ThemeId;
  layout: string;
}

/**
 * Six ready-made sessions. Each one runs its own simulated plant layout
 * (turning two-line conveyors with 2-4 AMRs) in addition to its scenario,
 * controllers, seed and theme.
 */
export const DEMOS: DemoPreset[] = [
  {
    id: "first-shift",
    title: "Nominal baseline",
    blurb: "Calm line with no generated disruptions. Good first run.",
    badge: "Baseline",
    scenario: "nominal",
    seed: 7,
    controllers: { amr_0: "fixed_roles", amr_1: "fixed_roles", claw_0: "fixed_roles" },
    speed: 5,
    theme: "sunny",
    layout: "plant_l_shape",
  },
  {
    id: "belt-blues",
    title: "Conveyor faults",
    blurb: "Belt slowdowns and jams on either conveyor segment.",
    badge: "Single fault",
    scenario: "single_conveyor",
    seed: 11,
    controllers: { amr_0: "fixed_roles", amr_1: "greedy_nearest", claw_0: "fixed_roles" },
    speed: 5,
    theme: "sky",
    layout: "plant_wide",
  },
  {
    id: "claw-drill",
    title: "Claw faults",
    blurb: "Grasp failures and payload drops at the claw station.",
    badge: "Single fault",
    scenario: "single_claw",
    seed: 3,
    controllers: { amr_0: "recovery_aware", amr_1: "recovery_aware", claw_0: "recovery_aware" },
    speed: 10,
    theme: "mint",
    layout: "plant_zigzag",
  },
  {
    id: "robot-downtime",
    title: "AMR outage and demand",
    blurb: "One robot offline while a demand surge builds the queue.",
    badge: "Compound",
    scenario: "compound_amr_demand",
    seed: 21,
    controllers: { amr_0: "recovery_aware", amr_1: "recovery_aware", claw_0: "greedy_nearest" },
    speed: 10,
    theme: "coral",
    layout: "plant_dual_line",
  },
  {
    id: "peak-week",
    title: "Severe shift",
    blurb: "Demand surges, sensor dropouts and belt faults together.",
    badge: "Stress",
    scenario: "shifted_severe",
    seed: 5,
    controllers: { amr_0: "recovery_aware", amr_1: "recovery_aware", claw_0: "recovery_aware" },
    speed: 10,
    theme: "grape",
    layout: "plant_loop",
  },
  {
    id: "night-crew",
    title: "Night crew",
    blurb: "Four robots on a serpentine line with a late demand spike.",
    badge: "Fleet",
    scenario: "single_demand",
    seed: 17,
    controllers: {
      amr_0: "greedy_nearest",
      amr_1: "greedy_nearest",
      claw_0: "fixed_roles",
      amr_2: "fixed_roles",
      amr_3: "greedy_nearest",
    },
    speed: 10,
    theme: "grape",
    layout: "plant_serpentine",
  },
  {
    id: "dock-rush",
    title: "Dock rush",
    blurb: "Long inbound run, two corners and a sensor dropout.",
    badge: "Layout",
    scenario: "single_sensor",
    seed: 29,
    controllers: { amr_0: "fixed_roles", amr_1: "greedy_nearest", claw_0: "fixed_roles" },
    speed: 10,
    theme: "sky",
    layout: "plant_dock",
  },
  {
    id: "corner-jam",
    title: "Corner jam",
    blurb: "Tight switchback with a belt jam right after the turn.",
    badge: "Layout",
    scenario: "single_conveyor",
    seed: 33,
    controllers: { amr_0: "recovery_aware", amr_1: "fixed_roles", claw_0: "recovery_aware" },
    speed: 5,
    theme: "coral",
    layout: "plant_switchback",
  },
  {
    id: "recovery-run",
    title: "Recovery drill",
    blurb: "Scripted fault storm that clears over the second half.",
    badge: "Recovery",
    scenario: "recovery_scripted",
    seed: 42,
    controllers: { amr_0: "recovery_aware", amr_1: "recovery_aware", claw_0: "recovery_aware" },
    speed: 10,
    theme: "lemon",
    layout: "plant_compact",
  },
];

export function presetById(id: string): DemoPreset | undefined {
  return DEMOS.find((demo) => demo.id === id);
}

export function renderDemos(
  container: HTMLElement,
  onPick: (demo: DemoPreset) => void,
): void {
  container.replaceChildren(
    ...DEMOS.map((demo) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "demo-card";
      card.dataset.demo = demo.id;
      card.dataset.tone = demo.theme;

      const meta = document.createElement("span");
      meta.className = "demo-meta";
      const dot = document.createElement("span");
      dot.className = "demo-dot";
      dot.setAttribute("aria-hidden", "true");
      const badge = document.createElement("span");
      badge.className = "demo-badge";
      badge.textContent = demo.badge;
      meta.append(dot, badge);

      const title = document.createElement("span");
      title.className = "demo-title";
      title.textContent = demo.title;

      const blurb = document.createElement("span");
      blurb.className = "demo-blurb";
      blurb.textContent = demo.blurb;

      card.append(meta, title, blurb);
      card.addEventListener("click", () => onPick(demo));
      return card;
    }),
  );
}

export function markActiveDemo(container: HTMLElement, id: string | null): void {
  for (const card of container.querySelectorAll<HTMLElement>(".demo-card")) {
    card.classList.toggle("active", card.dataset.demo === id);
  }
}
