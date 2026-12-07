import {
  createSession,
  fetchEpisode,
  fetchEpisodes,
  fetchFrames,
  fetchScenario,
  fetchScenarios,
  runCounterfactual,
  saveSession,
  validateEpisode,
  verifyReplay,
  type EpisodeDetail,
  type ScenarioDetail,
} from "./api";
import { FactoryScene } from "./scene/renderer";
import { decodeState } from "./model/state";
import type { EpisodeSummary, EventRecord, Frame, Hello, ReplayFrame } from "./model/types";
import { byId, fmt, option, toast } from "./ui/dom";
import { bindingFor, isTypingTarget, nextControlledAgent } from "./ui/keyboard";
import {
  renderAgents,
  renderEventLog,
  renderMetrics,
  renderTimeline,
} from "./ui/panels";
import { SessionSocket } from "./ws";

const TARGETS: Record<string, string[]> = {
  belt_slowdown: ["belt_a", "belt_b"],
  belt_jam: ["belt_a", "belt_b"],
  claw_grasp_failure: ["claw"],
  claw_payload_drop: ["claw"],
  amr_unavailable: ["amr_0", "amr_1"],
  demand_surge: ["demand"],
  sensor_dropout: ["sensor"],
};

interface AppState {
  detail: ScenarioDetail | null;
  hello: Hello | null;
  sessionId: string | null;
  socket: SessionSocket | null;
  scene: FactoryScene | null;
  running: boolean;
  frame: Frame | null;
  previous: Frame | null;
  events: Map<number, EventRecord>;
  controlled: string[];
  activeAgent: string | null;
  mode: "live" | "replay";
  episodes: EpisodeSummary[];
  replay: {
    episode: EpisodeDetail | null;
    frames: ReplayFrame[];
    index: number;
    timer: number;
    id: string | null;
  };
}

const app: AppState = {
  detail: null,
  hello: null,
  sessionId: null,
  socket: null,
  scene: null,
  running: false,
  frame: null,
  previous: null,
  events: new Map(),
  controlled: [],
  activeAgent: null,
  mode: "live",
  episodes: [],
  replay: { episode: null, frames: [], index: 0, timer: 0, id: null },
};

async function boot(): Promise<void> {
  const scenarios = await fetchScenarios();
  const scenarioSelect = byId<HTMLSelectElement>("scenario");
  scenarioSelect.replaceChildren(...scenarios.map((row) => option(row.name, `${row.name} · ${row.tier}`)));
  scenarioSelect.value = "nominal";
  await applyScenarioDetail();

  byId("start").addEventListener("click", () => void startSession());
  byId("play").addEventListener("click", () => {
    app.socket?.send({ type: "play" });
    app.running = true;
    setStatusNote("Running.");
  });
  byId("pause").addEventListener("click", () => {
    app.socket?.send({ type: "pause" });
    app.running = false;
    setStatusNote("Paused.");
  });
  byId("step").addEventListener("click", () => app.socket?.send({ type: "step" }));
  byId("reset").addEventListener("click", () => {
    app.socket?.send({ type: "reset", seeds: seedPayload() });
    app.running = false;
    resetTimeline();
  });
  byId("save").addEventListener("click", () => void onSave());
  byId("speed").addEventListener("change", () => {
    const speed = Number(byId<HTMLSelectElement>("speed").value);
    app.scene?.setSpeed(speed);
    app.socket?.send({ type: "set_speed", speed });
  });
  byId("scenario").addEventListener("change", () => void applyScenarioDetail());
  byId("show-faults").addEventListener("change", () => {
    if (app.scene) app.scene.setActiveEvents(activeEvents(), showFaults());
  });

  byId("agent-list").addEventListener("click", (event) => {
    const target = event.target as HTMLElement;
    const card = target.closest<HTMLElement>(".agent-card");
    if (!card?.dataset.agent) return;
    const agent = card.dataset.agent;
    if (app.controlled.includes(agent)) {
      app.socket?.send({ type: "release_control", agent });
      app.controlled = app.controlled.filter((item) => item !== agent);
      if (app.activeAgent === agent) app.activeAgent = app.controlled[0] ?? null;
    } else {
      app.socket?.send({ type: "take_control", agent });
      app.controlled = [...app.controlled, agent];
      app.activeAgent = agent;
    }
    app.scene?.setControlled(app.controlled);
    render();
  });

  byId("mode-live").addEventListener("click", () => setMode("live"));
  byId("mode-replay").addEventListener("click", () => void setMode("replay"));

  setupInject();
  setupReplayControls();

  window.addEventListener("keydown", onKeyDown);
  window.setInterval(() => {
    if (app.mode === "live" && app.hello) updateTickReadout();
  }, 120);

  await refreshEpisodes();
  setStatusNote("Ready. Start a session to run the line.");
  void bootstrapEmptyFrame();
}

async function bootstrapEmptyFrame(): Promise<void> {
  try {
    const detail = await fetchScenario("nominal");
    ensureScene(detail);
  } catch (error) {
    setStatusNote(`Could not reach the server: ${String(error)}`);
  }
}

function ensureScene(detail: ScenarioDetail): FactoryScene {
  if (!app.scene) {
    app.scene = new FactoryScene(byId<HTMLCanvasElement>("scene"), detail.layout);
  }
  return app.scene;
}

async function applyScenarioDetail(): Promise<void> {
  const name = byId<HTMLSelectElement>("scenario").value;
  try {
    const detail = await fetchScenario(name);
    app.detail = detail;
    ensureScene(detail);
    const controllers = detail.controllers.map((row) => row.id);
    for (const agent of ["amr_0", "amr_1", "claw_0"]) {
      const select = byId<HTMLSelectElement>(`ctrl-${agent}`);
      select.replaceChildren(...controllers.map((id) => option(id, id)));
      const preferred = detail.scenario.controllers?.[agent];
      select.value = controllers.includes(preferred) ? preferred : "fixed_roles";
    }
    byId<HTMLDivElement>("inject-note").textContent =
      "Event rates, severities and durations are synthetic design assumptions.";
    setStatusNote(`${name} · ${detail.scenario.tier} · horizon ${detail.scenario.horizon}`);
  } catch (error) {
    toast(String(error));
  }
}

function seedPayload(): Record<string, number> {
  const seed = Number(byId<HTMLInputElement>("seed").value);
  return { world: seed, events: seed, sensor: seed, controller: seed };
}

async function startSession(): Promise<void> {
  app.socket?.close();
  resetTimeline();
  const body = {
    scenario: byId<HTMLSelectElement>("scenario").value,
    overrides: {
      observation_level: Number(byId<HTMLSelectElement>("level").value),
      seeds: seedPayload(),
    },
    controllers: {
      amr_0: byId<HTMLSelectElement>("ctrl-amr_0").value,
      amr_1: byId<HTMLSelectElement>("ctrl-amr_1").value,
      claw_0: byId<HTMLSelectElement>("ctrl-claw_0").value,
    },
    backend: byId<HTMLSelectElement>("backend").value,
    human_wait: true,
  };
  try {
    const response = await createSession(body);
    app.sessionId = response.session_id;
    app.hello = response.hello;
    app.controlled = [...response.hello.human_agents];
    app.activeAgent = app.controlled[0] ?? null;
    ensureScene(app.detail ?? (await fetchScenario(body.scenario)));
    app.scene?.setControlled(app.controlled);
    app.scene?.setSpeed(response.hello.speed);
    applyHello(response.hello);
    app.socket = new SessionSocket(handleMessage, (status) => {
      const element = byId<HTMLSpanElement>("connection");
      element.textContent = status;
      element.className = `status ${status}`;
    });
    await app.socket.connect(response.session_id);
    setStatusNote(`Session ${response.session_id} ready. Press Play.`);
    toast(`Session ${response.session_id} started`, "info");
  } catch (error) {
    toast(String(error));
    setStatusNote("Session could not start.");
  }
}

function applyHello(hello: Hello): void {
  app.hello = hello;
  const scenario = hello.scenario;
  byId<HTMLDivElement>("tick-readout").textContent = "T+0000";
  byId<HTMLSpanElement>("fault-note").textContent =
    `${scenario.name} · L${scenario.observation_level} · seeds ` +
    `${scenario.seeds.world}/${scenario.seeds.events}/${scenario.seeds.sensor}/${scenario.seeds.controller} ` +
    `· ${hello.backend}`;
  render();
}

function handleMessage(message: Record<string, unknown>): void {
  const kind = message.type;
  if (kind === "hello") {
    applyHello(message as unknown as Hello);
    return;
  }
  if (kind === "frame") {
    const frame = message as unknown as Frame;
    app.previous = app.frame;
    app.frame = frame;
    for (const event of frame.events_new ?? []) app.events.set(event.event_id, event);
    app.scene?.pushFrame(frame, app.previous, app.running && app.mode === "live");
    app.scene?.setActiveEvents(activeEvents(), showFaults());
    app.scene?.setControlled(app.controlled);
    render();
    return;
  }
  if (kind === "injected" && message.event) {
    const event = message.event as unknown as EventRecord;
    app.events.set(event.event_id, event);
    app.scene?.setActiveEvents(activeEvents(), showFaults());
    render();
    toast(`Injected ${event.type} on ${event.target}`, "info");
    return;
  }
  if (kind === "event_rejected") {
    toast(`Rejected: ${String(message.reason)}`);
    return;
  }
  if (kind === "error") {
    toast(String(message.detail ?? message.code));
    return;
  }
  if (kind === "saved") {
    toast(`Saved ${String(message.episode_id)}`, "info");
    void refreshEpisodes();
    return;
  }
  if (kind === "control") {
    void refreshControl(String(message.agent), String(message.controller));
    return;
  }
  if (kind === "ended") {
    app.running = false;
    setStatusNote(`Episode ended at T+${String(message.tick)}. Save is available.`);
  }
}

async function refreshControl(agent: string, controller: string): Promise<void> {
  const hello = app.hello;
  if (hello) hello.controllers[agent] = controller;
  if (controller === "human") {
    if (!app.controlled.includes(agent)) app.controlled.push(agent);
    app.activeAgent = agent;
  } else {
    app.controlled = app.controlled.filter((item) => item !== agent);
    if (app.activeAgent === agent) app.activeAgent = app.controlled[0] ?? null;
  }
  app.scene?.setControlled(app.controlled);
  render();
}

function activeEvents(): EventRecord[] {
  if (!app.frame) return [...app.events.values()].filter((event) => event.end >= (app.hello?.scenario.horizon ?? 0));
  const ids = new Set(app.frame.active_events);
  return [...ids].map((id) => app.events.get(id)).filter((event): event is EventRecord => !!event);
}

function showFaults(): boolean {
  return byId<HTMLInputElement>("show-faults").checked;
}

function render(): void {
  const state = app.frame ? safeDecode(app.frame.state) : null;
  if (state) {
    renderMetrics(state, app.frame?.active_events.length ?? 0);
    renderTimeline([...app.events.values()], app.hello?.scenario.horizon ?? 600, state.tick);
  }
  renderAgents(app.hello, app.frame, state, app.controlled, app.activeAgent);
  renderEventLog([...app.events.values()]);
  updateTickReadout();
}

function safeDecode(state: number[]) {
  try {
    return decodeState(state);
  } catch {
    return null;
  }
}

function updateTickReadout(): void {
  const tick = app.frame?.tick ?? 0;
  byId<HTMLDivElement>("tick-readout").textContent = `T+${String(tick).padStart(4, "0")}`;
}

function resetTimeline(): void {
  app.frame = null;
  app.previous = null;
  app.events.clear();
  app.running = false;
  render();
}

function onKeyDown(event: KeyboardEvent): void {
  if (isTypingTarget(event.target)) return;
  if (event.code === "Tab") {
    event.preventDefault();
    app.activeAgent = nextControlledAgent(app.activeAgent, app.controlled);
    render();
    return;
  }
  if (app.mode !== "live" || !app.socket || !app.activeAgent) return;
  const binding = bindingFor(app.activeAgent, event.code);
  if (!binding) return;
  event.preventDefault();
  app.socket.send({ type: "human_action", agent: app.activeAgent, action: binding.action });
}

async function onSave(): Promise<void> {
  if (!app.sessionId) {
    toast("Start a session first.");
    return;
  }
  try {
    const saved = await saveSession(app.sessionId);
    toast(`Saved ${saved.episode_id}`, "info");
    await refreshEpisodes();
  } catch (error) {
    toast(String(error));
  }
}

function setupInject(): void {
  const typeSelect = byId<HTMLSelectElement>("inj-type");
  typeSelect.replaceChildren(...Object.keys(TARGETS).map((type) => option(type, type)));
  const targetSelect = byId<HTMLSelectElement>("inj-target");
  const sync = () => {
    const targets = TARGETS[typeSelect.value] ?? [];
    targetSelect.replaceChildren(...targets.map((target) => option(target, target)));
  };
  sync();
  typeSelect.addEventListener("change", sync);
  byId<HTMLFormElement>("inject-form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!app.socket || !app.sessionId) {
      toast("Start a session first.");
      return;
    }
    const severityText = byId<HTMLInputElement>("inj-severity").value;
    const type = typeSelect.value;
    const agents = Number(byId<HTMLInputElement>("inj-agents").value);
    app.socket.send({
      type: "inject_event",
      type_name: type,
      target: targetSelect.value,
      duration: Number(byId<HTMLInputElement>("inj-duration").value),
      severity: severityText === "" ? null : Number(severityText),
      agents: type === "amr_unavailable" ? agents : null,
    });
  });
}

function setupReplayControls(): void {
  byId("replay-play").addEventListener("click", () => toggleReplay());
  byId("replay-back").addEventListener("click", () => stepReplay(-1));
  byId("replay-forward").addEventListener("click", () => stepReplay(1));
  byId("load-episode").addEventListener("click", () => void loadEpisode());
  byId("scrubber").addEventListener("input", () => {
    const value = Number(byId<HTMLInputElement>("scrubber").value);
    showReplayIndex(value);
  });
  byId("verify").addEventListener("click", () => void verifyEpisode());
  byId("cf-run").addEventListener("click", () => void counterfactual());
}

async function setMode(mode: "live" | "replay"): Promise<void> {
  app.mode = mode;
  byId("mode-live").classList.toggle("active", mode === "live");
  byId("mode-replay").classList.toggle("active", mode === "replay");
  byId("replay-panel").hidden = mode !== "replay";
  document.body.classList.toggle("replay-mode", mode === "replay");
  if (mode === "replay") {
    app.socket?.send({ type: "pause" });
    app.running = false;
    await refreshEpisodes();
  }
}

async function refreshEpisodes(): Promise<void> {
  try {
    app.episodes = await fetchEpisodes();
  } catch (error) {
    toast(String(error));
    return;
  }
  const select = byId<HTMLSelectElement>("episode");
  select.replaceChildren(
    ...app.episodes.map((row) =>
      option(
        row.episode_id,
        `${row.episode_id} · ${row.delivered ?? 0} delivered · ${row.validation_ok ? "valid" : "check"}`,
      ),
    ),
  );
  if (app.episodes.length > 0) {
    byId<HTMLDivElement>("replay-status").textContent =
      `${app.episodes.length} recorded episode(s). Select one and press Load.`;
  }
}

async function loadEpisode(): Promise<void> {
  const id = byId<HTMLSelectElement>("episode").value;
  if (!id) return;
  try {
    const [detail, page] = await Promise.all([fetchEpisode(id), fetchFrames(id, 0, 4000)]);
    app.replay = { episode: detail, frames: page.frames, index: 0, timer: 0, id };
    const scrubber = byId<HTMLInputElement>("scrubber");
    scrubber.max = String(Math.max(page.frames.length - 1, 0));
    scrubber.value = "0";
    const cf = byId<HTMLSelectElement>("cf-event");
    if (detail.events.length === 0) {
      const empty = option("", "no events in episode");
      empty.disabled = true;
      cf.replaceChildren(empty);
    } else {
      cf.replaceChildren(
        ...detail.events.map((event) =>
          option(
            String(event.event_id ?? event.id),
            `#${String(event.event_id ?? event.id)} ${String(event.type ?? event.event_type)} ${String(event.target)}`,
          ),
        ),
      );
    }
    showReplayIndex(0);
    byId<HTMLDivElement>("replay-status").textContent =
      `${id} · ${page.frames.length} frames · ${detail.events.length} events`;
    setStatusNote(`Replay ${id}. Scrub or press Play.`);
  } catch (error) {
    toast(String(error));
  }
}

function showReplayIndex(index: number): void {
  const frames = app.replay.frames;
  if (frames.length === 0) return;
  const clamped = Math.max(0, Math.min(index, frames.length - 1));
  app.replay.index = clamped;
  const frame = frames[clamped];
  const fake: Frame = {
    type: "frame",
    tick: frame.tick,
    state: frame.state,
    active_events: frame.active_events,
    events_new: [],
    actions: frame.actions,
    rewards: {},
    masks: {},
    done: clamped === frames.length - 1,
  };
  app.frame = fake;
  app.scene?.pushFrame(fake, null, false);
  app.scene?.setActiveEvents(activeEvents(), showFaults());
  const scrubber = byId<HTMLInputElement>("scrubber");
  scrubber.value = String(clamped);
  render();
}

function stepReplay(delta: number): void {
  app.replay.timer = 0;
  showReplayIndex(app.replay.index + delta);
}

function toggleReplay(): void {
  if (app.replay.frames.length === 0) {
    toast("Load an episode first.");
    return;
  }
  if (app.replay.timer) {
    window.clearInterval(app.replay.timer);
    app.replay.timer = 0;
    byId("replay-play").textContent = "Play";
    return;
  }
  byId("replay-play").textContent = "Pause";
  app.replay.timer = window.setInterval(() => {
    if (app.replay.index >= app.replay.frames.length - 1) {
      toggleReplay();
      return;
    }
    showReplayIndex(app.replay.index + 1);
  }, 160);
}

async function verifyEpisode(): Promise<void> {
  const id = app.replay.id;
  if (!id) {
    toast("Load an episode first.");
    return;
  }
  try {
    const [result, report] = await Promise.all([verifyReplay(id), validateEpisode(id, false)]);
    const matched = Boolean(result.ok);
    const detail = matched
      ? `Replay verified over ${fmt(result.ticks_compared as number)} ticks`
      : `Mismatch at tick ${fmt(result.first_mismatch_tick as number)}`;
    byId<HTMLDivElement>("replay-status").textContent =
      `${detail} · validation ${report.ok ? "ok" : `${report.errors.length} error(s)`}`;
    toast(matched ? "Bit-exact replay confirmed" : detail, matched ? "info" : "error");
  } catch (error) {
    toast(String(error));
  }
}

async function counterfactual(): Promise<void> {
  const id = app.replay.id;
  if (!id) {
    toast("Load an episode first.");
    return;
  }
  const remove = Number(byId<HTMLSelectElement>("cf-event").value);
  const mode = byId<HTMLSelectElement>("cf-mode").value;
  try {
    const result = await runCounterfactual(id, remove, mode);
    const labels = result.labels as Record<string, unknown> | undefined;
    const deficit = (labels?.stage_deficit as number[] | undefined) ?? [];
    const latency = (labels?.stage_latency as number[] | undefined) ?? [];
    byId<HTMLDivElement>("replay-status").textContent =
      `Event ${remove} (${mode}): divergence ${fmt(result.first_divergence_tick as number)} · ` +
      `deficit [${deficit.join(", ")}] · latency [${latency.join(", ")}]`;
    toast("Counterfactual computed", "info");
  } catch (error) {
    toast(String(error));
  }
}

function setStatusNote(text: string): void {
  byId<HTMLSpanElement>("status-note").textContent = text;
}

void boot();
