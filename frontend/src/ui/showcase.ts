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
}

/**
 * Six ready-made shifts. They share the same physical floor (the world is
 * fixed by spec) but differ in scenario, controllers, seed and the LEGO set
 * dressing around the baseplate, so each demo reads as its own little scene.
 */
export const DEMOS: DemoPreset[] = [
  {
    id: "first-shift",
    title: "First Shift",
    blurb: "A calm line with no surprises. Learn where the boxes go.",
    badge: "Start here",
    scenario: "nominal",
    seed: 7,
    controllers: { amr_0: "fixed_roles", amr_1: "fixed_roles", claw_0: "fixed_roles" },
    speed: 5,
    theme: "sunny",
  },
  {
    id: "belt-blues",
    title: "Belt Blues",
    blurb: "Conveyors jam and slow down while the crew keeps sorting.",
    badge: "Easy",
    scenario: "single_conveyor",
    seed: 11,
    controllers: { amr_0: "fixed_roles", amr_1: "greedy_nearest", claw_0: "fixed_roles" },
    speed: 5,
    theme: "sky",
  },
  {
    id: "claw-drill",
    title: "Claw Drill",
    blurb: "The claw keeps missing its grip. Can the robots keep up?",
    badge: "Getting busy",
    scenario: "single_claw",
    seed: 3,
    controllers: { amr_0: "recovery_aware", amr_1: "recovery_aware", claw_0: "recovery_aware" },
    speed: 10,
    theme: "mint",
  },
  {
    id: "robot-downtime",
    title: "Robot Downtime",
    blurb: "A robot goes offline while a demand surge piles up boxes.",
    badge: "Getting busy",
    scenario: "compound_amr_demand",
    seed: 21,
    controllers: { amr_0: "recovery_aware", amr_1: "recovery_aware", claw_0: "greedy_nearest" },
    speed: 10,
    theme: "coral",
  },
  {
    id: "peak-week",
    title: "Peak Week",
    blurb: "Demand spikes, sensors glitch, everything happens at once.",
    badge: "Tough",
    scenario: "shifted_severe",
    seed: 5,
    controllers: { amr_0: "recovery_aware", amr_1: "recovery_aware", claw_0: "recovery_aware" },
    speed: 10,
    theme: "grape",
  },
  {
    id: "recovery-run",
    title: "Recovery Run",
    blurb: "A scripted fault storm rolls through, then slowly clears.",
    badge: "Tough",
    scenario: "recovery_scripted",
    seed: 42,
    controllers: { amr_0: "recovery_aware", amr_1: "recovery_aware", claw_0: "recovery_aware" },
    speed: 10,
    theme: "lemon",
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

      const icon = document.createElement("span");
      icon.className = "brick-icon";
      icon.setAttribute("aria-hidden", "true");

      const badge = document.createElement("span");
      badge.className = "demo-badge";
      badge.textContent = demo.badge;

      const title = document.createElement("span");
      title.className = "demo-title";
      title.textContent = demo.title;

      const blurb = document.createElement("span");
      blurb.className = "demo-blurb";
      blurb.textContent = demo.blurb;

      card.append(icon, badge, title, blurb);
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
