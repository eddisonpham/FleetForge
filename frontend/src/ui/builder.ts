import type { Layout } from "../model/types";

type Cell = [number, number];
type BeltKey = "belt_a" | "belt_b";
type SingleKey =
  | "infeed_buffer"
  | "infeed_pick"
  | "belt_load"
  | "claw_base"
  | "staging"
  | "staging_pick"
  | "shelf_drop";
type PropKind = "pallet" | "bin" | "charger" | "barrier";
type Tool =
  | BeltKey
  | SingleKey
  | PropKind
  | "shelf"
  | "obstacle"
  | "amr_0"
  | "amr_1"
  | "amr_2"
  | "amr_3"
  | "amr_4"
  | "amr_5"
  | "erase";

export interface Draft {
  belts: Record<BeltKey, Cell[]>;
  singles: Record<SingleKey, Cell | null>;
  shelf: Cell[];
  obstacles: Cell[];
  props: { kind: PropKind; cell: Cell }[];
  starts: (Cell | null)[];
}

const WIDTH = 20;
const HEIGHT = 12;

const SINGLES: SingleKey[] = [
  "infeed_buffer",
  "infeed_pick",
  "belt_load",
  "claw_base",
  "staging",
  "staging_pick",
  "shelf_drop",
];

const TOOLS: { id: Tool; label: string; tone: string }[] = [
  { id: "belt_a", label: "Belt A (inbound)", tone: "belt" },
  { id: "belt_b", label: "Belt B (outbound)", tone: "belt-alt" },
  { id: "infeed_buffer", label: "Infeed buffer", tone: "infeed" },
  { id: "infeed_pick", label: "Infeed pick", tone: "infeed-soft" },
  { id: "belt_load", label: "Belt load", tone: "infeed-soft" },
  { id: "claw_base", label: "Claw base", tone: "claw" },
  { id: "staging", label: "Staging", tone: "staging" },
  { id: "staging_pick", label: "Staging pick", tone: "staging-soft" },
  { id: "shelf_drop", label: "Shelf drop", tone: "shelf" },
  { id: "shelf", label: "Shelf cell", tone: "shelf" },
  { id: "obstacle", label: "Obstacle", tone: "obstacle" },
  { id: "pallet", label: "Pallet", tone: "pallet" },
  { id: "bin", label: "Bin", tone: "bin" },
  { id: "charger", label: "Charger", tone: "charger" },
  { id: "barrier", label: "Barrier", tone: "barrier" },
  { id: "amr_0", label: "AMR 1 start", tone: "amr" },
  { id: "amr_1", label: "AMR 2 start", tone: "amr" },
  { id: "amr_2", label: "AMR 3 start", tone: "amr" },
  { id: "amr_3", label: "AMR 4 start", tone: "amr" },
  { id: "amr_4", label: "AMR 5 start", tone: "amr" },
  { id: "amr_5", label: "AMR 6 start", tone: "amr" },
  { id: "erase", label: "Erase", tone: "erase" },
];

export function blankDraft(): Draft {
  return {
    belts: { belt_a: [], belt_b: [] },
    singles: {
      infeed_buffer: null,
      infeed_pick: null,
      belt_load: null,
      claw_base: null,
      staging: null,
      staging_pick: null,
      shelf_drop: null,
    },
    shelf: [],
    obstacles: [],
    props: [],
    starts: [null, null, null, null, null, null],
  };
}

export function defaultDraft(): Draft {
  const draft = blankDraft();
  draft.belts.belt_a = [
    [4, 5],
    [5, 5],
    [6, 5],
    [6, 6],
    [6, 7],
  ];
  draft.belts.belt_b = [
    [6, 8],
    [7, 8],
    [8, 8],
  ];
  draft.singles.infeed_buffer = [1, 5];
  draft.singles.infeed_pick = [2, 5];
  draft.singles.belt_load = [3, 5];
  draft.singles.claw_base = [9, 8];
  draft.singles.staging = [10, 8];
  draft.singles.staging_pick = [11, 8];
  draft.singles.shelf_drop = [12, 8];
  draft.shelf = [18, 19].flatMap((x) => [3, 4, 5, 6, 7, 8].map((y) => [x, y] as Cell));
  draft.obstacles = [
    [8, 2],
    [9, 2],
  ];
  draft.props = [
    { kind: "pallet", cell: [14, 5] },
    { kind: "pallet", cell: [14, 4] },
    { kind: "bin", cell: [15, 5] },
    { kind: "charger", cell: [2, 10] },
    { kind: "barrier", cell: [8, 9] },
    { kind: "barrier", cell: [9, 9] },
  ];
  draft.starts = [
    [2, 8],
    [10, 10],
    [16, 7],
    null,
  ];
  return draft;
}

function key(cell: Cell): string {
  return `${cell[0]},${cell[1]}`;
}

function same(a: Cell, b: Cell): boolean {
  return a[0] === b[0] && a[1] === b[1];
}

function adjacent(a: Cell, b: Cell): boolean {
  return Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) === 1;
}

function occupied(draft: Draft): Map<string, string> {
  const map = new Map<string, string>();
  for (const belt of ["belt_a", "belt_b"] as BeltKey[]) {
    draft.belts[belt].forEach((cell) => map.set(key(cell), belt));
  }
  for (const name of SINGLES) {
    const cell = draft.singles[name];
    if (cell) map.set(key(cell), name);
  }
  draft.shelf.forEach((cell) => map.set(key(cell), "shelf"));
  draft.obstacles.forEach((cell) => map.set(key(cell), "obstacle"));
  draft.props.forEach((prop) => map.set(key(prop.cell), prop.kind));
  draft.starts.forEach((cell, index) => {
    if (cell) map.set(key(cell), `amr_${index}`);
  });
  return map;
}

function removeAt(draft: Draft, cell: Cell): void {
  for (const belt of ["belt_a", "belt_b"] as BeltKey[]) {
    draft.belts[belt] = draft.belts[belt].filter((item) => !same(item, cell));
  }
  for (const name of SINGLES) {
    if (draft.singles[name] && same(draft.singles[name] as Cell, cell)) {
      draft.singles[name] = null;
    }
  }
  draft.shelf = draft.shelf.filter((item) => !same(item, cell));
  draft.obstacles = draft.obstacles.filter((item) => !same(item, cell));
  draft.props = draft.props.filter((prop) => !same(prop.cell, cell));
  draft.starts = draft.starts.map((item) => (item && same(item, cell) ? null : item));
}

function apply(draft: Draft, tool: Tool, cell: Cell): void {
  if (tool === "erase") {
    removeAt(draft, cell);
    return;
  }
  if (tool === "pallet" || tool === "bin" || tool === "charger" || tool === "barrier") {
    const index = draft.props.findIndex(
      (prop) => same(prop.cell, cell) && prop.kind === tool,
    );
    if (index >= 0) {
      draft.props.splice(index, 1);
      return;
    }
    if (!occupied(draft).has(key(cell))) draft.props.push({ kind: tool, cell });
    return;
  }
  if (tool === "shelf" || tool === "obstacle") {
    const list: Cell[] = tool === "shelf" ? draft.shelf : draft.obstacles;
    const index = list.findIndex((item) => same(item, cell));
    if (index >= 0) {
      list.splice(index, 1);
      return;
    }
    if (!occupied(draft).has(key(cell))) list.push(cell);
    return;
  }
  const owner = occupied(draft).get(key(cell));
  const movable = owner === undefined || owner.startsWith("amr_") || SINGLES.includes(owner as SingleKey);
  if (!movable) return;
  if (owner !== undefined) removeAt(draft, cell);

  if (
    tool === "amr_0" ||
    tool === "amr_1" ||
    tool === "amr_2" ||
    tool === "amr_3" ||
    tool === "amr_4" ||
    tool === "amr_5"
  ) {
    const index = Number(tool.split("_")[1]);
    draft.starts[index] = cell;
    return;
  }
  if (tool === "belt_a" || tool === "belt_b") {
    const path = draft.belts[tool];
    const last = path[path.length - 1];
    if (last && same(last, cell)) {
      path.pop();
      return;
    }
    if (path.some((item) => same(item, cell))) return;
    if (occupied(draft).has(key(cell))) return;
    if (last && !adjacent(last, cell)) return;
    if (path.length >= 5) return;
    path.push(cell);
    return;
  }
  draft.singles[tool] = cell;
}

export function draftToLayout(draft: Draft): Layout {
  const beltA = draft.belts.belt_a;
  const beltB = draft.belts.belt_b;
  return {
    id: "custom",
    grid: { width: WIDTH, height: HEIGHT },
    cells: {
      infeed_buffer: draft.singles.infeed_buffer as Cell,
      infeed_pick: draft.singles.infeed_pick as Cell,
      belt_load: draft.singles.belt_load as Cell,
      belt_a: beltA,
      belt_b: beltB,
      claw_base: draft.singles.claw_base as Cell,
      staging: draft.singles.staging as Cell,
      staging_pick: draft.singles.staging_pick as Cell,
      shelf_drop: draft.singles.shelf_drop as Cell,
      shelf: draft.shelf,
      obstacles: draft.obstacles,
    },
    props: draft.props.map((prop) => ({ kind: prop.kind, cell: prop.cell })),
    constants: {},
    belts: [
      { id: "belt_a", path: beltA, receives_from: null },
      { id: "belt_b", path: beltB, receives_from: "belt_a" },
    ],
    amr_starts: draft.starts.filter((cell): cell is Cell => cell !== null),
  };
}

export function validateDraft(draft: Draft): string[] {
  const problems: string[] = [];
  const beltA = draft.belts.belt_a;
  const beltB = draft.belts.belt_b;
  if (beltA.length === 0) problems.push("Paint at least one Belt A cell.");
  if (beltB.length === 0) problems.push("Paint at least one Belt B cell.");
  for (const name of SINGLES) {
    if (!draft.singles[name]) problems.push(`Place ${name.replaceAll("_", " ")}.`);
  }
  if (!draft.starts[0] || !draft.starts[1]) problems.push("Place the first two AMR starts.");
  if (beltA.length > 5 || beltB.length > 5) problems.push("A belt line holds at most 5 cells.");
  if (beltA.length > 0 && beltB.length > 0 && !adjacent(beltA[beltA.length - 1], beltB[0])) {
    problems.push("Belt B must start on a cell next to the last Belt A cell.");
  }
  if (beltA.length > 0 && draft.singles.belt_load) {
    if (!adjacent(draft.singles.belt_load, beltA[0])) {
      problems.push("Belt load must sit next to the first Belt A cell.");
    }
  }
  const blocked = occupied(draft);
  draft.starts.forEach((cell, index) => {
    if (!cell) return;
    const owner = blocked.get(key(cell));
    if (owner !== undefined && owner !== `amr_${index}`) {
      problems.push(`AMR ${index + 1} start sits on ${owner.replaceAll("_", " ")}.`);
    }
  });
  if (new Set(draft.starts.filter(Boolean).map((cell) => key(cell as Cell))).size !==
      draft.starts.filter(Boolean).length) {
    problems.push("AMR starts must be on distinct cells.");
  }
  const seen = new Set<string>();
  for (const [cell, owner] of occupied(draft)) {
    if (seen.has(cell)) problems.push(`Two elements share cell ${cell} (${owner}).`);
    seen.add(cell);
  }
  return problems;
}

function cellsOfDraft(draft: Draft): Map<string, { label: string; tone: string }> {
  const map = new Map<string, { label: string; tone: string }>();
  draft.belts.belt_a.forEach((cell, index) =>
    map.set(key(cell), { label: `A${index + 1}`, tone: "belt" }),
  );
  draft.belts.belt_b.forEach((cell, index) =>
    map.set(key(cell), { label: `B${index + 1}`, tone: "belt-alt" }),
  );
  for (const name of SINGLES) {
    const cell = draft.singles[name];
    if (!cell) continue;
    const short: Record<SingleKey, string> = {
      infeed_buffer: "IB",
      infeed_pick: "IP",
      belt_load: "LD",
      claw_base: "CL",
      staging: "ST",
      staging_pick: "SP",
      shelf_drop: "SD",
    };
    map.set(key(cell), { label: short[name], tone: name });
  }
  draft.shelf.forEach((cell) => map.set(key(cell), { label: "", tone: "shelf" }));
  draft.obstacles.forEach((cell) => map.set(key(cell), { label: "", tone: "obstacle" }));
  const propLabels: Record<PropKind, string> = {
    pallet: "P",
    bin: "B",
    charger: "C",
    barrier: "F",
  };
  draft.props.forEach((prop) =>
    map.set(key(prop.cell), { label: propLabels[prop.kind], tone: prop.kind }),
  );
  draft.starts.forEach((cell, index) => {
    if (cell) map.set(key(cell), { label: `R${index + 1}`, tone: "amr" });
  });
  return map;
}

export function setupBuilder(onStart: (layout: Layout) => void): void {
  const panel = document.getElementById("builder") as HTMLElement | null;
  const grid = document.getElementById("builder-grid") as HTMLElement | null;
  const tools = document.getElementById("builder-tools") as HTMLElement | null;
  const status = document.getElementById("builder-status") as HTMLElement | null;
  const start = document.getElementById("builder-start") as HTMLButtonElement | null;
  if (!panel || !grid || !tools || !status || !start) return;

  let draft = defaultDraft();
  let tool: Tool = "belt_a";

  tools.replaceChildren(
    ...TOOLS.map((entry) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "tool";
      button.dataset.tool = entry.id;
      button.dataset.tone = entry.tone;
      button.textContent = entry.label;
      button.addEventListener("click", () => {
        tool = entry.id;
        render();
      });
      return button;
    }),
  );

  for (let y = 0; y < HEIGHT; y += 1) {
    for (let x = 0; x < WIDTH; x += 1) {
      const cell = document.createElement("button");
      cell.type = "button";
      cell.className = "bcell";
      cell.dataset.cell = `${x},${y}`;
      cell.title = `(${x}, ${y})`;
      cell.addEventListener("click", () => {
        apply(draft, tool, [x, y]);
        render();
      });
      grid.append(cell);
    }
  }

  function render(): void {
    const map = cellsOfDraft(draft);
    for (const cell of grid!.querySelectorAll<HTMLButtonElement>(".bcell")) {
      const [x, y] = (cell.dataset.cell as string).split(",").map(Number);
      const entry = map.get(`${x},${y}`);
      cell.className = "bcell";
      cell.textContent = "";
      if (entry) {
        cell.classList.add("filled", `tone-${entry.tone}`);
        if (entry.label) cell.textContent = entry.label;
      }
    }
    for (const button of tools!.querySelectorAll<HTMLButtonElement>(".tool")) {
      button.classList.toggle("active", button.dataset.tool === tool);
    }
    const problems = validateDraft(draft);
    status!.replaceChildren(
      ...(problems.length === 0
        ? [Object.assign(document.createElement("p"), { textContent: "Floor ready." })]
        : problems.map((text) => {
            const row = document.createElement("p");
            row.textContent = text;
            row.className = "warn";
            return row;
          })),
    );
    start!.disabled = problems.length > 0;
  }

  document.getElementById("builder-reset")?.addEventListener("click", () => {
    draft = blankDraft();
    render();
  });
  document.getElementById("builder-default")?.addEventListener("click", () => {
    draft = defaultDraft();
    render();
  });
  let open = false;
  const setOpen = (value: boolean): void => {
    open = value;
    panel.hidden = !value;
    document.getElementById("builder-backdrop")!.hidden = !value;
    if (value) render();
  };
  document.getElementById("open-builder")?.addEventListener("click", () => setOpen(true));
  document.getElementById("builder-close")?.addEventListener("click", () => setOpen(false));
  document.getElementById("builder-backdrop")?.addEventListener("click", () => setOpen(false));
  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && open) setOpen(false);
  });
  start.addEventListener("click", () => {
    if (validateDraft(draft).length > 0) return;
    setOpen(false);
    onStart(draftToLayout(draft));
  });
  render();
}
