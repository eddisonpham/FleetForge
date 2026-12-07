import { byId } from "./dom";
import { TUTORIAL_PAGES, clampPage, type TutorialPage } from "./tutorial-model";

const SEEN_KEY = "fleetforge.tutorial.seen";

let pageIndex = 0;
let overlay: HTMLDivElement | null = null;
let body: HTMLDivElement | null = null;
let count: HTMLSpanElement | null = null;
let back: HTMLButtonElement | null = null;
let next: HTMLButtonElement | null = null;
let dots: HTMLDivElement | null = null;

function makePage(page: TutorialPage, index: number): HTMLElement {
  const wrapper = document.createElement("div");
  wrapper.className = "tut-page";

  const eyebrow = document.createElement("span");
  eyebrow.className = "tut-step";
  eyebrow.textContent = `Page ${index + 1} of ${TUTORIAL_PAGES.length}`;

  const title = document.createElement("h2");
  title.textContent = page.title;

  const lead = document.createElement("p");
  lead.className = "tut-lead";
  lead.textContent = page.lead;

  const list = document.createElement("ul");
  list.className = "tut-points";
  for (const point of page.points) {
    const item = document.createElement("li");
    const swatch = document.createElement("span");
    swatch.className = "tut-swatch";
    swatch.dataset.tone = point.tone;
    const text = document.createElement("div");
    const heading = document.createElement("strong");
    heading.textContent = point.title;
    const detail = document.createElement("p");
    detail.textContent = point.text;
    text.append(heading, detail);
    item.append(swatch, text);
    list.append(item);
  }

  const tip = document.createElement("p");
  tip.className = "tut-tip";
  tip.textContent = page.tip;

  wrapper.append(eyebrow, title, lead, list, tip);
  return wrapper;
}

function renderPage(): void {
  if (!body || !overlay) return;
  pageIndex = clampPage(pageIndex);
  body.replaceChildren(makePage(TUTORIAL_PAGES[pageIndex], pageIndex));
  body.scrollTop = 0;
  if (count) count.textContent = `${pageIndex + 1} / ${TUTORIAL_PAGES.length}`;
  if (back) back.disabled = pageIndex === 0;
  if (next) next.textContent = pageIndex === TUTORIAL_PAGES.length - 1 ? "Start exploring" : "Next";
  const dotRow = dots;
  if (dotRow) {
    for (const [index, dot] of [...dotRow.children].entries()) {
      dot.classList.toggle("active", index === pageIndex);
      dot.setAttribute("aria-current", index === pageIndex ? "true" : "false");
    }
  }
}

function markSeen(): void {
  try {
    window.localStorage.setItem(SEEN_KEY, "1");
  } catch {
    /* storage may be unavailable; the guide still works */
  }
}

export function closeTutorial(): void {
  if (!overlay) return;
  overlay.hidden = true;
  markSeen();
  byId<HTMLButtonElement>("open-tutorial").focus();
}

export function openTutorial(index = 0): void {
  if (!overlay) return;
  pageIndex = clampPage(index);
  renderPage();
  overlay.hidden = false;
  overlay.querySelector<HTMLButtonElement>("#tutorial-close")?.focus();
}

export function isTutorialOpen(): boolean {
  return !!overlay && !overlay.hidden;
}

function shift(delta: number): void {
  pageIndex = clampPage(pageIndex + delta);
  renderPage();
}

export function setupTutorial(): void {
  overlay = byId<HTMLDivElement>("tutorial");
  overlay.replaceChildren();

  const card = document.createElement("div");
  card.className = "tut-card";
  card.setAttribute("role", "dialog");
  card.setAttribute("aria-modal", "true");
  card.setAttribute("aria-label", "How to play FleetForge");

  const header = document.createElement("div");
  header.className = "tut-head";
  const brand = document.createElement("div");
  brand.className = "tut-brand";
  const brick = document.createElement("span");
  brick.className = "tut-brick";
  brick.setAttribute("aria-hidden", "true");
  const heading = document.createElement("div");
  const kicker = document.createElement("span");
  kicker.className = "tut-kicker";
  kicker.textContent = "How to play";
  const title = document.createElement("h1");
  title.textContent = "Factory guide";
  heading.append(kicker, title);
  brand.append(brick, heading);

  const close = document.createElement("button");
  close.type = "button";
  close.id = "tutorial-close";
  close.className = "btn tiny";
  close.textContent = "Close";
  close.addEventListener("click", closeTutorial);
  header.append(brand, close);

  body = document.createElement("div");
  body.className = "tut-body";

  const footer = document.createElement("div");
  footer.className = "tut-foot";
  const dotRow = document.createElement("div");
  dotRow.className = "tut-dots";
  dots = dotRow;
  TUTORIAL_PAGES.forEach((page, index) => {
    const dot = document.createElement("button");
    dot.type = "button";
    dot.className = "tut-dot";
    dot.setAttribute("aria-label", `Page ${index + 1}: ${page.title}`);
    dot.addEventListener("click", () => {
      pageIndex = index;
      renderPage();
    });
    dotRow.append(dot);
  });

  const controls = document.createElement("div");
  controls.className = "tut-controls";
  count = document.createElement("span");
  count.className = "tut-count";
  back = document.createElement("button");
  back.type = "button";
  back.id = "tutorial-back";
  back.className = "btn";
  back.textContent = "Back";
  back.addEventListener("click", () => shift(-1));
  next = document.createElement("button");
  next.type = "button";
  next.id = "tutorial-next";
  next.className = "btn primary";
  next.textContent = "Next";
  next.addEventListener("click", () => {
    if (pageIndex >= TUTORIAL_PAGES.length - 1) {
      closeTutorial();
      return;
    }
    shift(1);
  });
  controls.append(count, back, next);

  const skip = document.createElement("button");
  skip.type = "button";
  skip.id = "tutorial-skip";
  skip.className = "tut-skip";
  skip.textContent = "Skip the guide";
  skip.addEventListener("click", closeTutorial);

  footer.append(dots, controls, skip);
  card.append(header, body, footer);
  overlay.append(card);

  overlay.addEventListener("click", (event) => {
    if (event.target === overlay) closeTutorial();
  });

  document.addEventListener("keydown", (event) => {
    if (!isTutorialOpen()) return;
    if (event.key === "Escape") {
      event.preventDefault();
      closeTutorial();
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      shift(1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      shift(-1);
    }
  });

  byId("open-tutorial").addEventListener("click", () => openTutorial(0));
  renderPage();
}

export function maybeOpenTutorial(): void {
  let seen = false;
  try {
    seen = window.localStorage.getItem(SEEN_KEY) === "1";
  } catch {
    seen = false;
  }
  if (!seen) openTutorial(0);
}
