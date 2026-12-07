import type { EventRecord, Frame, Hello, SimState } from "../model/types";
import { AGENT_IDS } from "../model/types";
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
  "delivered",
  "arrived",
  "dropped",
  "rejected",
  "robot bumps",
  "invalid moves",
  "demand",
  "active surprises",
  "exit: supply",
  "exit: transport",
  "exit: transfer",
];

function paintMetrics(values: string[], activeIndex = -1): void {
  const list = byId<HTMLDListElement>("metrics");
  list.replaceChildren(
    ...METRIC_LABELS.map((label, index) => {
      const wrapper = document.createElement("div");
      const term = document.createElement("dt");
      term.textContent = label;
      const detail = document.createElement("dd");
      detail.textContent = values[index] ?? "—";
      if (index === 1 || (index === activeIndex && Number(values[index]) > 0)) {
        detail.className = "hot";
      }
      wrapper.append(term, detail);
      return wrapper;
    }),
  );
}

export function renderMetrics(state: SimState, activeCount: number): void {
  const waiting =
    state.infeedCount +
    state.beltASlots.filter((id) => id >= 0).length +
    state.beltBSlots.filter((id) => id >= 0).length +
    state.stagingCount;
  paintMetrics(
    [
      String(waiting),
      String(state.counters.delivered),
      String(state.counters.arrivals),
      String(state.counters.dropped),
      String(state.counters.rejected),
      String(state.counters.blocked_moves),
      String(state.counters.invalid_actions),
      `${(state.demandMult / 1000).toFixed(2)}×`,
      String(activeCount),
      String(state.counters.exit_supply),
      String(state.counters.exit_transport),
      String(state.counters.exit_transfer),
    ],
    8,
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
  container.replaceChildren(
    ...AGENT_IDS.map((agent) => {
      const card = document.createElement("div");
      card.className = "agent-card";
      card.dataset.agent = agent;
      if (activeAgent === agent) card.classList.add("controlled");
      if (controlled.includes(agent)) card.classList.add("yours");

      const name = document.createElement("span");
      name.className = "agent-name";
      name.textContent = agentLabel(agent);
      name.dataset.kind = agent.startsWith("claw") ? "claw" : agent === "amr_0" ? "amr0" : "amr1";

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
  box.textContent = "No line running yet. Pick a demo above, or start a session.";
  return box;
}

function describe(agent: string, state: SimState, frame: Frame | null): string {
  if (agent === "claw_0") {
    const held = state.clawHeld >= 0 ? `holding box ${state.clawHeld}` : "empty";
    const action = frame?.actions?.[agent];
    const note = action?.valid === false ? " · move blocked" : "";
    return `${clawPhaseLabel(state.clawPhase)} · ${held}${note}`;
  }
  const index = agent === "amr_0" ? 0 : 1;
  const amr = state.amrs[index];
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
    empty.textContent = "Nothing has happened yet. Start a shift to see events.";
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
