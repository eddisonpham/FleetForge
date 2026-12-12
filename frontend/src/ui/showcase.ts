import type { ExampleRun } from "../model/types";

const CREDITS = new Intl.NumberFormat("en-US");

/** The nine example runs, as the server lists them from the example catalogue. */
export type DemoPreset = ExampleRun;

/** One example card: every string the card shows, built from the run's measured numbers. */
export interface DemoCardSpec {
  id: string;
  tone: string;
  badge: string;
  title: string;
  blurb: string;
  profit: string;
  detail: string;
}

/** Profit line of a card, in credits. */
export function profitLabel(profit: number): string {
  return `${CREDITS.format(profit)} cr profit`;
}

/** Everything one card shows; pure so the tests need no DOM. */
export function cardSpec(demo: DemoPreset): DemoCardSpec {
  return {
    id: demo.id,
    tone: demo.theme,
    badge: demo.badge,
    title: demo.title,
    blurb: demo.blurb,
    profit: profitLabel(demo.profit),
    detail:
      `Revenue ${CREDITS.format(demo.revenue)} · cost ${CREDITS.format(demo.cost_total)} · ` +
      `${demo.shipped} products shipped in 600 ticks`,
  };
}

export function renderDemos(
  container: HTMLElement,
  demos: DemoPreset[],
  onPick: (demo: DemoPreset) => void,
): void {
  container.replaceChildren(
    ...demos.map((demo) => {
      const spec = cardSpec(demo);
      const card = document.createElement("button");
      card.type = "button";
      card.className = "demo-card";
      card.dataset.demo = spec.id;
      card.dataset.tone = spec.tone;

      const meta = document.createElement("span");
      meta.className = "demo-meta";
      const dot = document.createElement("span");
      dot.className = "demo-dot";
      dot.setAttribute("aria-hidden", "true");
      const badge = document.createElement("span");
      badge.className = "demo-badge";
      badge.textContent = spec.badge;
      meta.append(dot, badge);

      const title = document.createElement("span");
      title.className = "demo-title";
      title.textContent = spec.title;

      const blurb = document.createElement("span");
      blurb.className = "demo-blurb";
      blurb.textContent = spec.blurb;

      const profit = document.createElement("span");
      profit.className = "demo-profit";
      profit.textContent = spec.profit;
      profit.title = spec.detail;

      card.append(meta, title, blurb, profit);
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
