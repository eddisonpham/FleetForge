import type { Economics, EventRecord, Frame, Hello, SimState } from "../model/types";
import {
  MATERIAL_LABELS,
  PRODUCT_MATERIALS,
  RAW_MATERIALS,
  cssMaterialColor,
} from "../scene/palette";
import { byId } from "./dom";
import {
  agentLabel,
  clawPhaseLabel,
  controllerLabel,
  eventLabel,
  maskLabels,
} from "./labels";

const METRIC_LABELS = [
  "boxes waiting",
  "shelf stock",
  "products made",
  "van shipped",
  "net profit",
  "revenue",
  "cost",
  "arrived",
  "dropped",
  "rejected",
  "robot bumps",
  "invalid moves",
  "demand",
  "active events",
];

const CREDITS = new Intl.NumberFormat("en-US");

function credits(value: number | undefined): string {
  return value === undefined ? "—" : CREDITS.format(value);
}

function paintMetrics(values: string[], activeIndex = -1): void {
  const list = byId<HTMLDListElement>("metrics");
  list.replaceChildren(
    ...METRIC_LABELS.map((label, index) => {
      const wrapper = document.createElement("div");
      const term = document.createElement("dt");
      term.textContent = label;
      const detail = document.createElement("dd");
      detail.textContent = values[index] ?? "—";
      if (index === 4 || (index === activeIndex && Number(values[index]) > 0)) {
        detail.className = "hot";
      }
      wrapper.append(term, detail);
      return wrapper;
    }),
  );
}

function legendChip(material: number, count: number | null): HTMLElement {
  const chip = document.createElement("span");
  chip.className = "legend-chip";
  const dot = document.createElement("i");
  dot.className = "dot";
  dot.style.background = cssMaterialColor(material);
  const label = document.createElement("b");
  label.textContent = MATERIAL_LABELS[material];
  chip.append(dot, label);
  if (count !== null) {
    const value = document.createElement("em");
    value.textContent = String(count);
    chip.append(value);
    chip.title = `${MATERIAL_LABELS[material]}: ${count} made`;
  } else {
    chip.title = `raw material: ${MATERIAL_LABELS[material]}`;
  }
  return chip;
}

/**
 * Material legend: the three raw materials, then one chip per recipe with the count made so far.
 * A live frame and a replay both call this, so the legend always matches the scene.
 */
export function renderLegend(counts?: Record<string, number>): void {
  const legend = byId<HTMLDivElement>("legend");
  legend.replaceChildren(
    ...RAW_MATERIALS.map((material) => legendChip(material, null)),
    ...PRODUCT_MATERIALS.map((material) =>
      legendChip(material, counts ? (counts[MATERIAL_LABELS[material]] ?? 0) : null),
    ),
  );
}

export function renderMetrics(
  state: SimState,
  activeCount: number,
  economics?: Economics,
): void {
  const total = state.belts.reduce((sum, belt) => sum + belt.slots.filter((id) => id >= 0).length, 0);
  const waiting = state.infeedCount + total + state.stagingCount;
  const stock = Math.max(state.counters.delivered - state.counters.shipped, 0);
  paintMetrics(
    [
      String(waiting),
      String(stock),
      String(state.counters.combined),
      String(state.counters.shipped),
      credits(economics?.profit),
      credits(economics?.revenue),
      credits(economics?.cost_total),
      String(state.counters.arrivals),
      String(state.counters.dropped),
      String(state.counters.rejected),
      String(state.counters.blocked_moves),
      String(state.counters.invalid_actions),
      `${(state.demandMult / 1000).toFixed(2)}×`,
      String(activeCount),
    ],
    13,
  );
}

export function renderPlaceholderMetrics(): void {
  paintMetrics(METRIC_LABELS.map(() => "—"));
}

export function renderAgents(
  hello: Hello | null,
  frame: Frame | null,
  state: SimState | null,
  controlled: string[],
  activeAgent: string | null,
): void {
  const container = byId<HTMLDivElement>("agent-list");
  if (!hello || !state) {
    container.replaceChildren(emptyAgents());
    return;
  }
  // A replay can hold a smaller fleet than the live session: show only the agents it has.
  const present = hello.agents.filter((agent) => {
    if (!agent.startsWith("amr_")) return true;
    return Number(agent.split("_")[1]) < state.amrs.length;
  });
  container.replaceChildren(
    ...present.map((agent) => {
      const card = document.createElement("div");
      card.className = "agent-card";
      card.dataset.agent = agent;
      if (activeAgent === agent) card.classList.add("controlled");
      if (controlled.includes(agent)) card.classList.add("yours");

      const name = document.createElement("span");
      name.className = "agent-name";
      name.textContent = agentLabel(agent);
      name.dataset.kind = agent.startsWith("claw") ? "claw" : "amr";

      const status = document.createElement("span");
      status.className = "agent-tag";
      if (controlled.includes(agent)) {
        status.textContent = activeAgent === agent ? "you · driving" : "you";
      } else {
        status.textContent = controllerLabel(hello.controllers[agent]);
      }

      const detail = document.createElement("span");
      detail.className = "agent-detail";
      detail.textContent = describe(agent, state, frame);

      const values = frame?.masks?.[agent] ?? [];
      const names = maskLabels(agent);
      const legal = names.filter((_, index) => values[index]).join(", ");
      card.title = legal ? `Legal actions: ${legal}` : "Legal actions unavailable";

      card.append(name, detail, status);
      return card;
    }),
  );
}

function emptyAgents(): HTMLElement {
  const box = document.createElement("div");
  box.className = "agent-empty";
  box.textContent = "No session running. Select an example run or start a session.";
  return box;
}

function describe(agent: string, state: SimState, frame: Frame | null): string {
  if (agent.startsWith("claw_")) {
    const claw = state.claws[Number(agent.split("_")[1])] ?? {
      phase: state.clawPhase,
      timer: state.clawTimer,
      held: state.clawHeld,
    };
    const held = claw.held >= 0 ? `holding box ${claw.held}` : "empty";
    const action = frame?.actions?.[agent];
    const note = action?.valid === false ? " · move blocked" : "";
    return `${clawPhaseLabel(claw.phase)} · ${held}${note}`;
  }
  const index = agent.startsWith("amr_") ? Number(agent.split("_")[1]) : 0;
  const amr = state.amrs[index];
  if (!amr) return "not in this run";
  const cargo = amr.carrying >= 0 ? `box ${amr.carrying}${amr.processed ? " · ready" : " · raw"}` : "empty";
  return `(${amr.x}, ${amr.y}) · ${cargo}`;
}

export function renderEventLog(events: EventRecord[]): void {
  const list = byId<HTMLUListElement>("event-log");
  const badge = byId<HTMLSpanElement>("event-count");
  badge.textContent = String(events.length);
  if (events.length === 0) {
    const empty = document.createElement("li");
    empty.className = "event-empty";
    empty.textContent = "No events yet. Start a session to populate the log.";
    list.replaceChildren(empty);
    return;
  }
  list.replaceChildren(
    ...events
      .slice()
      .sort((a, b) => b.event_id - a.event_id)
      .slice(0, 40)
      .map((event) => {
        const item = document.createElement("li");
        item.dataset.family = event.family;
        if (event.source === "human") item.classList.add("human");

        const onset = document.createElement("span");
        onset.className = "event-tick";
        onset.textContent = `T+${event.onset}`;

        const name = document.createElement("span");
        name.className = "event-name";
        name.textContent = eventLabel(event.type);
        name.title = event.type;

        const target = document.createElement("span");
        target.className = "event-detail";
        target.textContent = `${event.target} · ${event.duration} ticks · severity ${event.severity}`;

        const source = document.createElement("span");
        source.className = "event-source";
        source.textContent = event.source === "human" ? "you" : event.source;
        item.append(onset, name, target, source);
        return item;
      }),
  );
}

export function renderTimeline(events: EventRecord[], horizon: number, tick: number): void {
  const timeline = byId<HTMLDivElement>("timeline");
  timeline.replaceChildren();
  const span = Math.max(horizon, 1);
  for (const event of events) {
    const bar = document.createElement("div");
    bar.className = "timeline-event";
    bar.dataset.family = event.family;
    bar.style.left = `${(event.onset / span) * 100}%`;
    bar.style.width = `${Math.max((event.duration / span) * 100, 0.5)}%`;
    bar.style.top = `${event.family === "conveyor" ? 3 : event.family === "claw" ? 8 : 13}px`;
    bar.title = `${eventLabel(event.type)} on ${event.target} · T+${event.onset} to T+${event.end}`;
    timeline.append(bar);
  }
  const marker = document.createElement("div");
  marker.className = "timeline-marker";
  marker.style.left = `${(Math.min(tick, span) / span) * 100}%`;
  timeline.append(marker);
}
