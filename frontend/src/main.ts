import {
  closeSession,
  closeSessionOnUnload,
  createSession,
  fetchEpisode,
  fetchEpisodes,
  fetchExamples,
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
import type { ThemeId } from "./scene/palette";
import { beltCount, beltTargetNames } from "./model/layout";
import { decodeState } from "./model/state";
import type {
  EpisodeSummary,
  EventRecord,
  Frame,
  Hello,
  Layout,
  ReplayFrame,
} from "./model/types";
import { setupBuilder } from "./ui/builder";
import {
  INJECT_COOLDOWN_MS,
  INJECT_DURATION,
  INJECT_SEVERITY,
  clampNumber,
  controlState,
} from "./ui/controls";
import { byId, fmt, option, toast } from "./ui/dom";
import { bindingFor, isTypingTarget, nextControlledAgent } from "./ui/keyboard";
import { humanize, tierLabel } from "./ui/labels";
import {
  renderAgents,
  renderEventLog,
  renderLegend,
  renderMetrics,
  renderPlaceholderMetrics,
  renderTimeline,
} from "./ui/panels";
import { markActiveDemo, renderDemos, type DemoPreset } from "./ui/showcase";
import { isTutorialOpen, maybeOpenTutorial, setupTutorial } from "./ui/tutorial";
import { SessionSocket } from "./ws";

const EVENT_TYPES = [
  "belt_slowdown",
  "belt_jam",
  "machine_breakdown",
  "claw_grasp_failure",
  "claw_payload_drop",
  "amr_unavailable",
  "demand_surge",
  "sensor_dropout",
];

/** Fault targets of one event type in this layout (docs/06 section 3, decision D-037). */
function targetsFor(type: string, layout: Layout | null): string[] {
  const lines = beltTargetNames(layout ? beltCount(layout) : 2);
  const amrs = Array.from({ length: layout?.amr_starts?.length ?? 2 }, (_, i) => `amr_${i}`);
  switch (type) {
    case "belt_slowdown":
    case "belt_jam":
    case "machine_breakdown":
      return lines;
    case "claw_grasp_failure":
    case "claw_payload_drop":
      return ["claw"];
    case "amr_unavailable":
      return amrs;
    case "demand_surge":
      return ["demand"];
    default:
      return ["sensor"];
  }
}

let syncInjectTargets: () => void = () => {};

interface AppState {
  detail: ScenarioDetail | null;
  hello: Hello | null;
  sessionId: string | null;
  socket: SessionSocket | null;
  scene: FactoryScene | null;
  sceneLayoutId: string | null;
  running: boolean;
  frame: Frame | null;
  previous: Frame | null;
  events: Map<number, EventRecord>;
  controlled: string[];
  activeAgent: string | null;
  mode: "live" | "replay";
  episodes: EpisodeSummary[];
  theme: ThemeId;
  busy: { start: boolean; save: boolean; load: boolean; inject: boolean; control: boolean };
  /** Tick of the saved frame; null until the run is saved. */
  savedTick: number | null;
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
  sceneLayoutId: null,
  running: false,
  frame: null,
  previous: null,
  events: new Map(),
  controlled: [],
  activeAgent: null,
  mode: "live",
  episodes: [],
  theme: "sunny",
  busy: { start: false, save: false, load: false, inject: false, control: false },
  savedTick: null,
  replay: { episode: null, frames: [], index: 0, timer: 0, id: null },
};

let activeDemo: string | null = null;
let closeDemoDrawer: () => void = () => {};
let replayMaterials = new Map<number, number>();
let replayMix: Record<string, number> | undefined;
// Live view kept aside while the replay panel scrubs or shows another floor.
let liveFrame: Frame | null = null;
let livePrevious: Frame | null = null;
const liveEvents = new Map<number, EventRecord>();

/** Enable only the controls the current state can honour, so no click is a silent no-op. */
function syncControls(): void {
  const state = controlState({
    sessionId: app.sessionId,
    mode: app.mode,
    running: app.running,
    tick: app.frame?.tick ?? 0,
    horizon: app.hello?.scenario.horizon ?? 600,
    saved: app.savedTick !== null,
    replayLoaded: app.replay.id !== null,
    busy: app.busy,
  });
  const buttons: Record<string, boolean> = {
    play: state.play,
    pause: state.pause,
    step: state.step,
    reset: state.reset,
    save: state.save,
    start: state.start,
    "inj-submit": state.inject,
    "load-episode": state.load && app.mode === "replay" && app.episodes.length > 0,
  };
  for (const [id, enabled] of Object.entries(buttons)) {
    const element = document.getElementById(id) as HTMLButtonElement | null;
    if (element) element.disabled = !enabled;
  }
  const speed = byId<HTMLSelectElement>("speed");
  speed.disabled = !state.speed;
  byId<HTMLButtonElement>("start").textContent = app.busy.start ? "Starting…" : "Start session";
  for (const card of document.querySelectorAll<HTMLButtonElement>("#demo-cards .demo-card")) {
    card.disabled = !state.demos;
  }
  const replayReady = app.mode === "replay" && app.replay.id !== null;
  for (const id of ["replay-back", "replay-forward", "replay-play", "verify", "cf-run"]) {
    const element = document.getElementById(id) as HTMLButtonElement | null;
    if (element) element.disabled = !replayReady;
  }
  const hint = byId<HTMLSpanElement>("guard-hint");
  if (hint) {
    hint.textContent = app.sessionId
      ? app.savedTick !== null
        ? "Saved. Press Reset to run again."
        : ""
      : "";
  }
}

/** Ask before a new run replaces a run in progress. */
function confirmReplaceRun(): boolean {
  const tick = app.frame?.tick ?? 0;
  if (app.savedTick !== null || tick > 0) {
    return window.confirm("Stop the current run and start a new session?");
  }
  return true;
}

/** Box id to material, from a live frame (docs/09 section 7). */
function frameMaterials(frame: Frame): Map<number, number> {
  const map = new Map<number, number>();
  for (const [id, material] of Object.entries(frame.box_materials ?? {})) {
    map.set(Number(id), Number(material));
  }
  return map;
}

/** Box id to material, rebuilt from a recorded episode for replay. */
function episodeMaterials(detail: EpisodeDetail): Map<number, number> {
  const map = new Map<number, number>();
  for (const row of detail.boxes ?? []) {
    const id = Number(row.box_id);
    const material = Number(row.material);
    if (Number.isFinite(id) && Number.isFinite(material)) map.set(id, material);
  }
  return map;
}

/** Events of a recorded episode keyed by id, for the log and timeline. */
function episodeEventMap(detail: EpisodeDetail): Map<number, EventRecord> {
  return new Map(
    (detail.events as unknown as EventRecord[])
      .filter((event) => Number.isFinite(Number(event.event_id)))
      .map((event) => [Number(event.event_id), event]),
  );
}

/** Products made per recipe from a recorded summary. */
function episodeMix(detail: EpisodeDetail): Record<string, number> | undefined {
  const products = detail.summary?.products;
  return products && typeof products === "object" ? (products as Record<string, number>) : undefined;
}

async function boot(): Promise<void> {
  const scenarios = await fetchScenarios();
  const scenarioSelect = byId<HTMLSelectElement>("scenario");
  scenarioSelect.replaceChildren(
    ...scenarios.map((row) =>
      option(row.name, `${humanize(row.name)} · ${tierLabel(row.tier)}`),
    ),
  );
  scenarioSelect.value = "nominal";
  await applyScenarioDetail();

  try {
    const examples = await fetchExamples();
    renderDemos(byId<HTMLDivElement>("demo-cards"), examples, (demo) => void applyDemo(demo));
  } catch (error) {
    toast(`Example runs unavailable: ${String(error)}`);
  }

  byId("start").addEventListener("click", () => {
    if (app.busy.start || !confirmReplaceRun()) return;
    void startSession(false);
  });
  byId("play").addEventListener("click", () => {
    if (!app.sessionId) {
      toast("Start a session first.");
      return;
    }
    if (app.running) return;
    app.socket?.send({ type: "play" });
    app.running = true;
    setRunState("running");
    setStatusNote("Running.");
    syncControls();
  });
  byId("pause").addEventListener("click", () => {
    if (!app.running) return;
    app.socket?.send({ type: "pause" });
    app.running = false;
    setRunState("paused");
    setStatusNote("Paused.");
    syncControls();
  });
  byId("step").addEventListener("click", () => {
    if (!app.sessionId) {
      toast("Start a session first.");
      return;
    }
    app.socket?.send({ type: "step" });
    setStatusNote("One step sent.");
    syncControls();
  });
  byId("reset").addEventListener("click", () => {
    if (!app.sessionId) {
      toast("Start a session first.");
      return;
    }
    app.socket?.send({ type: "reset", seeds: seedPayload() });
    app.running = false;
    setRunState("paused");
    resetTimeline();
    setStatusNote("Reset to tick 0.");
    syncControls();
  });
  byId("save").addEventListener("click", () => void onSave());
  byId("speed").addEventListener("change", () => {
    if (!app.sessionId) {
      toast("Start a session first.");
      return;
    }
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
    if (app.mode !== "live") {
      toast("Switch to Live to take control.");
      return;
    }
    if (!app.sessionId) {
      toast("Start a session first.");
      return;
    }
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
  setupTutorial();
  setupDemoDrawer();
  setupBuilder((layout) => {
    setStatusNote("Starting a session on your floor…");
    void startSession(false, layout);
  });

  window.addEventListener("keydown", onKeyDown);
  window.addEventListener("pagehide", () => {
    if (app.sessionId) closeSessionOnUnload(app.sessionId);
  });
  window.addEventListener("beforeunload", (event) => {
    if (app.sessionId && app.frame && app.frame.tick > 0 && app.savedTick === null) {
      event.preventDefault();
      event.returnValue = "";
    }
  });
  window.setInterval(() => {
    if (app.mode === "live" && app.hello) updateTickReadout();
  }, 120);

  await refreshEpisodes();
  renderPlaceholderMetrics();
  render();
  setRunState("idle");
  setStatusNote("Ready. Open Example runs or start a session.");
  void bootstrapEmptyFrame();
  maybeOpenTutorial();
}

async function bootstrapEmptyFrame(): Promise<void> {
  try {
    const detail = await fetchScenario("nominal");
    ensureScene(detail.layout, detail);
  } catch (error) {
    setStatusNote(`Could not reach the server: ${String(error)}`);
  }
}

function setupDemoDrawer(): void {
  const drawer = byId<HTMLElement>("demo-drawer");
  const backdrop = byId<HTMLElement>("demo-backdrop");
  const close = (): void => {
    const wasOpen = drawer.classList.contains("open");
    drawer.classList.remove("open");
    drawer.setAttribute("aria-hidden", "true");
    backdrop.hidden = true;
    byId("open-demos").setAttribute("aria-expanded", "false");
    if (wasOpen) byId<HTMLButtonElement>("open-demos").focus();
  };
  closeDemoDrawer = close;
  byId("open-demos").addEventListener("click", () => {
    drawer.classList.add("open");
    drawer.setAttribute("aria-hidden", "false");
    backdrop.hidden = false;
    byId("open-demos").setAttribute("aria-expanded", "true");
    byId<HTMLButtonElement>("close-demos").focus();
  });
  byId("close-demos").addEventListener("click", close);
  backdrop.addEventListener("click", close);
  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && drawer.classList.contains("open")) close();
  });
}

function ensureScene(layout: Layout, detail?: ScenarioDetail): FactoryScene {
  if (detail) app.detail = detail;
  const layoutId = layout.id ?? "custom";
  if (app.scene && app.sceneLayoutId !== layoutId) {
    app.scene.dispose();
    app.scene = null;
    app.sceneLayoutId = null;
  }
  if (!app.scene) {
    app.scene = new FactoryScene(byId<HTMLCanvasElement>("scene"), layout);
    app.sceneLayoutId = layoutId;
    app.scene.setTheme(app.theme);
    app.scene.setSpeed(Number(byId<HTMLSelectElement>("speed").value));
  }
  return app.scene;
}

function applyTheme(theme: ThemeId): void {
  app.theme = theme;
  app.scene?.setTheme(theme);
}

async function applyDemo(demo: DemoPreset): Promise<void> {
  if (!confirmReplaceRun()) return;
  if (app.busy.start) return;
  activeDemo = demo.id;
  markActiveDemo(byId<HTMLDivElement>("demo-cards"), activeDemo);
  applyTheme(demo.theme as ThemeId);
  byId<HTMLSelectElement>("scenario").value = demo.scenario;
  byId<HTMLInputElement>("seed").value = String(demo.seed);
  byId<HTMLSelectElement>("speed").value = String(demo.speed);
  await applyScenarioDetail();
  for (const [agent, wanted] of Object.entries(demo.controllers)) {
    const select = document.getElementById(`ctrl-${agent}`) as HTMLSelectElement | null;
    if (select && [...select.options].some((row) => row.value === wanted)) {
      select.value = wanted;
    }
  }
  await startSession(true, demo.layout, demo.controllers);
  closeDemoDrawer();
}

async function applyScenarioDetail(): Promise<void> {
  const name = byId<HTMLSelectElement>("scenario").value;
  try {
    const detail = await fetchScenario(name);
    app.detail = detail;
    ensureScene(detail.layout, detail);
    const controllers = detail.controllers.map((row) => row.id);
    renderControllerFields(detail.layout, controllers, detail.scenario.controllers);
    setStatusNote(
      `${humanize(name)} · ${detail.scenario.horizon} ticks`,
    );
  } catch (error) {
    toast(String(error));
  }
}

function layoutAgents(layout: Layout): string[] {
  const amrs = layout.amr_starts?.length ?? 2;
  const claws = layout.claws?.length ?? 1;
  return [
    ...Array.from({ length: amrs }, (_, index) => `amr_${index}`),
    ...Array.from({ length: claws }, (_, index) => `claw_${index}`),
  ];
}

/** One controller select per agent of the floor, so a second claw is steerable too. */
function renderControllerFields(
  layout: Layout,
  controllers: string[],
  preferred: Record<string, string> | undefined,
): void {
  const host = document.getElementById("controller-fields") as HTMLDivElement | null;
  if (!host) return;
  host.replaceChildren(
    ...layoutAgents(layout).map((agent) => {
      const label = document.createElement("label");
      label.className = "field";
      const title = document.createElement("span");
      title.textContent = agent.startsWith("claw_")
        ? `Claw ${Number(agent.slice(5)) + 1}`
        : `AMR ${Number(agent.slice(4)) + 1}`;
      const select = document.createElement("select");
      select.id = `ctrl-${agent}`;
      select.dataset.agent = agent;
      select.replaceChildren(...controllers.map((id) => option(id, controllerName(id))));
      const wanted = preferred?.[agent];
      select.value = wanted && controllers.includes(wanted) ? wanted : "fixed_roles";
      label.append(title, select);
      return label;
    }),
  );
}

function controllerName(id: string): string {
  const names: Record<string, string> = {
    idle: "idle",
    random_valid: "wanders",
    dispatch: "dispatch",
    fixed_roles: "crew",
    greedy_nearest: "nearest first",
    recovery_aware: "cautious",
    pibt: "cooperative",
    human: "you drive",
  };
  return names[id] ?? id;
}

function seedPayload(): Record<string, number> {
  const seed = Number(byId<HTMLInputElement>("seed").value);
  return { world: seed, events: seed, sensor: seed, controller: seed };
}

async function startSession(
  fromDemo = false,
  layout?: Layout | string,
  preset?: Record<string, string>,
): Promise<void> {
  if (app.busy.start) return;
  if (app.mode === "replay") await setMode("live");
  app.busy.start = true;
  syncControls();
  app.socket?.close();
  if (app.sessionId) {
    const previous = app.sessionId;
    app.sessionId = null;
    try {
      await closeSession(previous);
    } catch {
      /* the previous session may already be gone */
    }
  }
  resetTimeline();
  const speed = Number(byId<HTMLSelectElement>("speed").value);
  const body: Record<string, unknown> = {
    scenario: byId<HTMLSelectElement>("scenario").value,
    overrides: {
      observation_level: Number(byId<HTMLSelectElement>("level").value),
      seeds: seedPayload(),
    },
    controllers: {
      ...Object.fromEntries(
        [...document.querySelectorAll<HTMLSelectElement>("[data-agent]")].map((select) => [
          select.dataset.agent as string,
          select.value,
        ]),
      ),
      // A demo names a controller for every agent of its plant, including stations that the
      // current scenario floor does not show yet. Those values win over a stale select.
      ...(preset ?? {}),
    },
    backend: byId<HTMLSelectElement>("backend").value,
    human_wait: true,
  };
  if (layout) body.layout = layout;
  try {
    const response = await createSession(body);
    app.sessionId = response.session_id;
    app.hello = response.hello;
    app.controlled = [...response.hello.human_agents];
    app.activeAgent = app.controlled[0] ?? null;
    ensureScene(response.hello.layout, app.detail ?? undefined);
    app.scene?.setControlled(app.controlled);
    app.scene?.setSpeed(speed);
    applyHello(response.hello);
    app.socket = new SessionSocket(handleMessage, (status) => {
      const element = byId<HTMLSpanElement>("connection");
      element.textContent = status;
      element.className = `status ${status}`;
    });
    await app.socket.connect(response.session_id);
    app.socket.send({ type: "set_speed", speed });
    setRunState("paused");
    setStatusNote("Session ready. Press Play to begin.");
    if (!fromDemo) {
      activeDemo = null;
      markActiveDemo(byId<HTMLDivElement>("demo-cards"), null);
    }
  } catch (error) {
    toast(String(error));
    setStatusNote("Session could not start. Try again.");
  } finally {
    app.busy.start = false;
    syncControls();
  }
}

function applyHello(hello: Hello): void {
  app.hello = hello;
  syncInjectTargets();
  if (app.detail) {
    renderControllerFields(
      hello.layout,
      app.detail.controllers.map((row) => row.id),
      hello.controllers,
    );
  }
  const scenario = hello.scenario;
  byId<HTMLDivElement>("tick-readout").textContent = "T+0000";
  byId<HTMLSpanElement>("fault-note").textContent =
    `${humanize(scenario.name)} · ${scenario.horizon} ticks`;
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
    livePrevious = liveFrame;
    liveFrame = frame;
    for (const event of frame.events_new ?? []) liveEvents.set(event.event_id, event);
    if (app.mode !== "live") return;
    app.previous = app.frame;
    app.frame = frame;
    for (const event of frame.events_new ?? []) app.events.set(event.event_id, event);
    app.scene?.setBoxMaterials(frameMaterials(frame));
    app.scene?.setProductMix(frame.products);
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
    toast(`Injected ${eventName(event.type)} on ${event.target}`, "info");
    return;
  }
  if (kind === "event_rejected") {
    toast(`Could not inject: ${String(message.reason)}`);
    return;
  }
  if (kind === "error") {
    if (message.code === "finished") {
      app.running = false;
      setRunState("finished");
      syncControls();
    }
    toast(String(message.detail ?? message.code));
    return;
  }
  if (kind === "saved") {
    app.savedTick = app.frame?.tick ?? 0;
    toast(`Saved ${String(message.episode_id)}. Press Reset to run again.`, "info");
    void refreshEpisodes();
    syncControls();
    return;
  }
  if (kind === "control") {
    void refreshControl(String(message.agent), String(message.controller));
    return;
  }
  if (kind === "ended") {
    app.running = false;
    setRunState("finished");
    setStatusNote(`Episode complete at T+${String(message.tick)}. Save it to replay.`);
    syncControls();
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
  if (!app.frame) {
    return [...app.events.values()].filter((event) => event.end >= (app.hello?.scenario.horizon ?? 0));
  }
  const ids = new Set(app.frame.active_events);
  return [...ids].map((id) => app.events.get(id)).filter((event): event is EventRecord => !!event);
}

function showFaults(): boolean {
  return byId<HTMLInputElement>("show-faults").checked;
}

function render(): void {
  const state = app.frame ? safeDecode(app.frame.state) : null;
  const hello = activeHello();
  if (state) {
    renderMetrics(state, app.frame?.active_events.length ?? 0, app.frame?.economics);
    renderTimeline([...app.events.values()], activeHorizon(), state.tick);
  } else {
    renderPlaceholderMetrics();
  }
  renderAgents(
    hello,
    app.frame,
    state,
    app.mode === "live" ? app.controlled : [],
    app.mode === "live" ? app.activeAgent : null,
  );
  renderEventLog([...app.events.values()]);
  renderLegend(app.mode === "replay" ? replayMix : app.frame?.products);
  updateTickReadout();
  syncControls();
}

/** Hello used by the panels: the live session, or the loaded episode's own fleet. */
function activeHello(): Hello | null {
  if (app.mode === "replay" && app.replay.episode) return replayHello(app.replay.episode);
  return app.hello;
}

function activeHorizon(): number {
  if (app.mode === "replay" && app.replay.episode) {
    return Number(app.replay.episode.manifest.horizon ?? 600);
  }
  return app.hello?.scenario.horizon ?? 600;
}

/** Build the panel fleet of a recorded episode from its manifest controllers. */
function replayHello(detail: EpisodeDetail): Hello | null {
  const raw = (detail.manifest.controllers ?? {}) as Record<string, unknown>;
  const agents = Object.keys(raw);
  if (agents.length === 0) return app.hello;
  const controllers: Record<string, string> = {};
  for (const agent of agents) {
    const value = raw[agent];
    if (typeof value === "string") {
      controllers[agent] = value;
    } else if (typeof value === "object" && value && "id" in value) {
      controllers[agent] = String((value as { id?: unknown }).id ?? "fixed_roles");
    } else {
      controllers[agent] = "fixed_roles";
    }
  }
  const base = app.hello;
  const layout = detail.layout ?? base?.layout;
  if (!layout) return base;
  return {
    type: "hello",
    session_id: "",
    layout,
    scenario: base?.scenario ?? {
      name: String(detail.manifest.scenario_name ?? "episode"),
      tier: String(detail.manifest.tier ?? "nominal"),
      horizon: Number(detail.manifest.horizon ?? 600),
      observation_level: Number(detail.manifest.observation_level ?? 1),
      seeds: {},
      hash: "",
    },
    agents,
    controllers,
    human_agents: [],
    speed: 5,
    human_wait: false,
    backend: String(detail.manifest.backend ?? "python"),
    assumptions_note: "",
  };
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
  app.savedTick = null;
  liveFrame = null;
  livePrevious = null;
  liveEvents.clear();
  render();
}

function isModalOpen(): boolean {
  return (
    byId<HTMLElement>("demo-drawer").classList.contains("open") ||
    !byId<HTMLElement>("builder").hidden
  );
}

function onKeyDown(event: KeyboardEvent): void {
  if (isTutorialOpen() || isTypingTarget(event.target)) return;
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if (isModalOpen()) return;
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
  if (app.busy.save || app.savedTick !== null) return;
  app.busy.save = true;
  syncControls();
  try {
    const saved = await saveSession(app.sessionId);
    app.savedTick = app.frame?.tick ?? 0;
    await refreshEpisodes();
    toast(`Saved run ${saved.episode_id}. Press Reset to run again.`, "info");
  } catch (error) {
    toast(String(error));
  } finally {
    app.busy.save = false;
    syncControls();
  }
}

function setupInject(): void {
  const typeSelect = byId<HTMLSelectElement>("inj-type");
  typeSelect.replaceChildren(...EVENT_TYPES.map((type) => option(type, eventName(type))));
  const targetSelect = byId<HTMLSelectElement>("inj-target");
  const agentsInput = byId<HTMLInputElement>("inj-agents");
  const fleetSize = () =>
    Math.max(1, (app.hello?.agents ?? []).filter((agent) => agent.startsWith("amr_")).length);
  const clampAgents = () => {
    const fleet = fleetSize();
    agentsInput.max = String(fleet);
    const wanted = Number(agentsInput.value);
    if (!Number.isFinite(wanted) || wanted < 1 || wanted > fleet) {
      agentsInput.value = String(fleet);
    }
  };
  const sync = () => {
    const targets = targetsFor(typeSelect.value, app.hello?.layout ?? null);
    targetSelect.replaceChildren(...targets.map((target) => option(target, targetLabel(target))));
    clampAgents();
  };
  syncInjectTargets = sync;
  sync();
  typeSelect.addEventListener("change", sync);
  byId<HTMLFormElement>("inject-form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!app.socket || !app.sessionId) {
      toast("Start a session first.");
      return;
    }
    if (app.busy.inject) return;
    const durationInput = byId<HTMLInputElement>("inj-duration");
    const severityInput = byId<HTMLInputElement>("inj-severity");
    const type = typeSelect.value;
    clampAgents();
    const duration = clampNumber(
      durationInput.value,
      INJECT_DURATION.min,
      INJECT_DURATION.max,
      20,
    );
    const severityText = severityInput.value.trim();
    const severity =
      severityText === ""
        ? null
        : clampNumber(severityText, INJECT_SEVERITY.min, INJECT_SEVERITY.max, 500);
    const agents = Number(agentsInput.value);
    const usesAgents = type === "amr_unavailable" || type === "sensor_dropout";
    durationInput.value = String(duration);
    if (severity !== null) severityInput.value = String(severity);
    app.busy.inject = true;
    syncControls();
    window.setTimeout(() => {
      app.busy.inject = false;
      syncControls();
    }, INJECT_COOLDOWN_MS);
    app.socket.send({
      type: "inject_event",
      type_name: type,
      target: targetSelect.value,
      duration,
      severity,
      agents: usesAgents ? agents : null,
    });
    setStatusNote("Disruption sent.");
  });
}

function eventName(type: string): string {
  const names: Record<string, string> = {
    belt_slowdown: "belt slows down",
    belt_jam: "belt jam",
    machine_breakdown: "machine breakdown",
    claw_grasp_failure: "claw misses",
    claw_payload_drop: "box slips",
    amr_unavailable: "robot offline",
    demand_surge: "demand surge",
    sensor_dropout: "sensor glitch",
  };
  return names[type] ?? type.replace(/_/g, " ");
}

function targetLabel(target: string): string {
  const names: Record<string, string> = {
    belt_a: "belt A",
    belt_b: "belt B",
    claw: "claw",
    demand: "demand",
    sensor: "sensor",
  };
  if (target in names) return names[target];
  if (target.startsWith("belt_")) {
    const line = Number(target.slice("belt_".length));
    return Number.isNaN(line) ? target : `belt ${line + 1}`;
  }
  if (target.startsWith("amr_")) return `AMR ${Number(target.slice(4)) + 1}`;
  return target;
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
  const previous = app.mode;
  app.mode = mode;
  if (mode === "live") stopReplayTimer();
  byId("mode-live").classList.toggle("active", mode === "live");
  byId("mode-replay").classList.toggle("active", mode === "replay");
  byId("mode-live").setAttribute("aria-selected", String(mode === "live"));
  byId("mode-replay").setAttribute("aria-selected", String(mode === "replay"));
  byId("replay-panel").hidden = mode !== "replay";
  document.body.classList.toggle("replay-mode", mode === "replay");
  if (mode === "replay") {
    app.socket?.send({ type: "pause" });
    app.running = false;
    setRunState("paused");
    await refreshEpisodes();
    const episode = app.replay.episode;
    if (episode && app.replay.frames.length > 0) {
      replayMaterials = episodeMaterials(episode);
      replayMix = episodeMix(episode);
      app.events = episodeEventMap(episode);
      if (episode.layout) ensureScene(episode.layout);
      showReplayIndex(app.replay.index);
    }
    setStatusNote("Replay mode. Load a saved run to scrub and verify it.");
  } else {
    restoreLiveView();
    setStatusNote("Live mode. Press Play to run the session.");
  }
  if (previous !== mode) render();
  syncControls();
}

/** Put the live floor and its last frame back after a replay on another layout. */
function restoreLiveView(): void {
  if (app.sessionId && app.hello && liveFrame) {
    app.frame = liveFrame;
    app.previous = livePrevious;
    app.events = new Map(liveEvents);
    ensureScene(app.hello.layout);
    app.scene?.setBoxMaterials(frameMaterials(liveFrame));
    app.scene?.setProductMix(liveFrame.products);
    app.scene?.pushFrame(liveFrame, livePrevious, false);
    app.scene?.setActiveEvents(activeEvents(), showFaults());
    app.scene?.setControlled(app.controlled);
  } else if (!app.sessionId) {
    app.frame = null;
    app.previous = null;
    app.events.clear();
    void bootstrapEmptyFrame().then(() => render());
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
        `${row.scenario} · ${row.delivered ?? 0} delivered · ${row.profit ?? 0} cr · ` +
          `${row.validation_ok ? "valid" : "check"}`,
      ),
    ),
  );
  if (app.episodes.length > 0) {
    byId<HTMLDivElement>("replay-status").textContent =
      `${app.episodes.length} recorded episode${app.episodes.length === 1 ? "" : "s"}. ` +
      "Select one and press Load.";
  }
}

async function loadEpisode(): Promise<void> {
  if (app.mode !== "replay") {
    toast("Switch to Replay to load a saved run.");
    return;
  }
  const id = byId<HTMLSelectElement>("episode").value;
  if (!id) {
    toast("No saved runs yet. Save an episode first.");
    return;
  }
  if (app.busy.load) return;
  stopReplayTimer();
  app.busy.load = true;
  syncControls();
  try {
    const [detail, page] = await Promise.all([fetchEpisode(id), fetchFrames(id, 0, 4000)]);
    app.replay = { episode: detail, frames: page.frames, index: 0, timer: 0, id };
    replayMaterials = episodeMaterials(detail);
    replayMix = episodeMix(detail);
    app.events = episodeEventMap(detail);
    if (detail.layout) ensureScene(detail.layout);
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
      `${id} · ${page.frames.length} ${page.frames.length === 1 ? "frame" : "frames"} · ` +
      `${detail.events.length} ${detail.events.length === 1 ? "event" : "events"}`;
    setStatusNote(`Replaying ${id}. Scrub or press Play.`);
  } catch (error) {
    toast(String(error));
  } finally {
    app.busy.load = false;
    syncControls();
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
  app.scene?.setBoxMaterials(replayMaterials);
  app.scene?.setProductMix(replayMix);
  app.scene?.pushFrame(fake, null, false);
  app.scene?.setActiveEvents(activeEvents(), showFaults());
  const scrubber = byId<HTMLInputElement>("scrubber");
  scrubber.value = String(clamped);
  render();
}

function stopReplayTimer(): void {
  if (app.replay.timer) {
    window.clearInterval(app.replay.timer);
    app.replay.timer = 0;
    byId("replay-play").textContent = "Play";
  }
}

function stepReplay(delta: number): void {
  if (app.mode !== "replay" || app.replay.frames.length === 0) return;
  stopReplayTimer();
  showReplayIndex(app.replay.index + delta);
}

function toggleReplay(): void {
  if (app.mode !== "replay") {
    toast("Switch to Replay to watch a saved run.");
    return;
  }
  if (app.replay.frames.length === 0) {
    toast("Load an episode first.");
    return;
  }
  if (app.replay.timer) {
    stopReplayTimer();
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
  if (app.busy.load) return;
  try {
    const [result, report] = await Promise.all([verifyReplay(id), validateEpisode(id, false)]);
    const matched = Boolean(result.ok);
    const detail = matched
      ? `Replay verified over ${fmt(result.ticks_compared as number)} ticks`
      : `Mismatch at tick ${fmt(result.first_mismatch_tick as number)}`;
    byId<HTMLDivElement>("replay-status").textContent =
      `${detail} · validation ${report.ok ? "ok" : `${report.errors.length} error(s)`}`;
    toast(matched ? "Bit-exact replay verified" : detail, matched ? "info" : "error");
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

function setRunState(state: "idle" | "running" | "paused" | "finished"): void {
  const pill = byId<HTMLSpanElement>("run-state");
  pill.textContent = state;
  pill.className = `pill${state === "running" ? "" : " soft"}`;
}

function setStatusNote(text: string): void {
  byId<HTMLSpanElement>("status-note").textContent = text;
}

void boot();
