export function byId<T extends HTMLElement>(id: string): T {
  const element = document.getElementById(id);
  if (!element) throw new Error(`missing element #${id}`);
  return element as T;
}

export function option(value: string, label: string, selected = false): HTMLOptionElement {
  const element = document.createElement("option");
  element.value = value;
  element.textContent = label;
  element.selected = selected;
  return element;
}

export function fmt(value: number | undefined | null): string {
  return value === undefined || value === null ? "—" : String(value);
}

let toastTimer = 0;

export function toast(message: string, kind: "error" | "info" = "error"): void {
  const element = byId<HTMLDivElement>("toast");
  element.hidden = false;
  element.textContent = message;
  element.className = `toast ${kind}`;
  element.title = "Click to dismiss";
  element.onclick = () => {
    window.clearTimeout(toastTimer);
    element.hidden = true;
  };
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => {
    element.hidden = true;
  }, 5000);
}
