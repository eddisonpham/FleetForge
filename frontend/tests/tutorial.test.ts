import { describe, expect, it } from "vitest";

import {
  TUTORIAL_PAGES,
  clampPage,
  nextPage,
  previousPage,
} from "../src/ui/tutorial-model";

describe("tutorial pages", () => {
  it("has a full guide with unique titles and content", () => {
    expect(TUTORIAL_PAGES.length).toBeGreaterThanOrEqual(6);
    expect(new Set(TUTORIAL_PAGES.map((page) => page.title)).size).toBe(TUTORIAL_PAGES.length);
    for (const page of TUTORIAL_PAGES) {
      expect(page.title.length).toBeGreaterThan(0);
      expect(page.lead.length).toBeGreaterThan(0);
      expect(page.points.length).toBeGreaterThan(0);
      expect(page.tip.length).toBeGreaterThan(0);
      for (const point of page.points) {
        expect(point.title.length).toBeGreaterThan(0);
        expect(point.text.length).toBeGreaterThan(0);
        expect(["blue", "slate", "teal", "amber", "violet", "rose"]).toContain(point.tone);
      }
    }
  });

  it("clamps, advances and rewinds page indices", () => {
    expect(clampPage(-3)).toBe(0);
    expect(clampPage(999)).toBe(TUTORIAL_PAGES.length - 1);
    expect(clampPage(Number.NaN)).toBe(0);
    expect(nextPage(0)).toBe(1);
    expect(previousPage(0)).toBe(0);
    expect(nextPage(TUTORIAL_PAGES.length - 1)).toBe(TUTORIAL_PAGES.length - 1);
    expect(previousPage(TUTORIAL_PAGES.length - 1)).toBe(TUTORIAL_PAGES.length - 2);
  });
});
