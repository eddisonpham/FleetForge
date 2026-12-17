import type {
  EpisodeSummary,
  ExampleRun,
  Frame,
  Hello,
  Layout,
  ReplayFrame,
  ScenarioSummary,
} from "./model/types";

export interface ControllerOption {
  id: string;
  source: string;
}

export interface ScenarioDetail {
  scenario: {
    name: string;
    tier: string;
    description: string;
    horizon: number;
    observation_level: number;
    controllers: Record<string, string>;
  };
  hash: string;
  layout: Layout;
  controllers: ControllerOption[];
  native_available: boolean;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: unknown };
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      /* keep status text */
    }
    throw new Error(`${response.status}: ${detail}`);
  }
  return (await response.json()) as T;
}

export function fetchScenarios(): Promise<ScenarioSummary[]> {
  return request("/api/scenarios");
}

export function fetchScenario(name: string): Promise<ScenarioDetail> {
  return request(`/api/scenarios/${encodeURIComponent(name)}`);
}

export interface SessionResponse {
  session_id: string;
  hello: Hello;
  frame: Frame;
}

export function createSession(body: Record<string, unknown>): Promise<SessionResponse> {
  return request("/api/sessions", { method: "POST", body: JSON.stringify(body) });
}

export function closeSession(sessionId: string): Promise<{ closed: boolean }> {
  return request(`/api/sessions/${sessionId}`, { method: "DELETE" });
}

export function closeSessionOnUnload(sessionId: string): void {
  void fetch(`/api/sessions/${sessionId}`, { method: "DELETE", keepalive: true }).catch(
    () => undefined,
  );
}

export function saveSession(sessionId: string): Promise<{ episode_id: string }> {
  return request(`/api/sessions/${sessionId}/save`, { method: "POST" });
}

export function fetchEpisodes(): Promise<EpisodeSummary[]> {
  return request("/api/episodes");
}

export function fetchExamples(): Promise<ExampleRun[]> {
  return request("/api/examples");
}

export interface EpisodeDetail {
  manifest: Record<string, unknown> & { events?: unknown[] };
  summary: Record<string, unknown>;
  events: Record<string, unknown>[];
  boxes: Record<string, unknown>[];
  layout?: Layout | null;
}

export function fetchEpisode(id: string): Promise<EpisodeDetail> {
  return request(`/api/episodes/${encodeURIComponent(id)}`);
}

export interface FramePage {
  from: number;
  to: number;
  total: number;
  frames: ReplayFrame[];
}

export function fetchFrames(id: string, start = 0, stop = 2000): Promise<FramePage> {
  const params = new URLSearchParams({ start: String(start), stop: String(stop) });
  return request(`/api/episodes/${encodeURIComponent(id)}/frames?${params.toString()}`);
}

export interface ValidationReport {
  ok: boolean;
  errors: { id: string; table: string; row: number; reason: string }[];
}

export function validateEpisode(id: string, deep: boolean): Promise<ValidationReport> {
  return request(`/api/episodes/${encodeURIComponent(id)}/validate`, {
    method: "POST",
    body: JSON.stringify({ deep }),
  });
}

export function verifyReplay(id: string): Promise<Record<string, unknown>> {
  return request(`/api/episodes/${encodeURIComponent(id)}/replay`, { method: "POST" });
}

export function runCounterfactual(
  id: string,
  remove: number,
  mode: string,
): Promise<Record<string, unknown>> {
  return request(`/api/episodes/${encodeURIComponent(id)}/counterfactual`, {
    method: "POST",
    body: JSON.stringify({ remove, mode }),
  });
}
