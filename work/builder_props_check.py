"""Browser check: every builder tool is reachable and props actually land on the floor."""

from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8000"
TOOLS = 22


def main() -> int:
    failures: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(URL)
        page.wait_for_timeout(1200)
        page.evaluate("document.getElementById('tutorial')?.setAttribute('hidden','')")
        page.click("#open-builder")
        page.wait_for_timeout(400)
        buttons = page.locator("#builder-tools .tool")
        count = buttons.count()
        print("tool buttons", count)
        if count != TOOLS:
            failures.append(f"expected {TOOLS} tools, found {count}")
        for index in range(count):
            box = buttons.nth(index).bounding_box()
            label = buttons.nth(index).inner_text()
            if box is None or box["height"] < 18 or box["width"] < 40:
                failures.append(f"tool {label!r} is not reachable: {box}")
        for tool, cell in (("pallet", "17,5"), ("bin", "17,6"), ("charger", "0,11"), ("barrier", "18,1")):
            page.click(f'#builder-tools .tool[data-tool="{tool}"]')
            page.click(f'#builder-grid .bcell[data-cell="{cell}"]')
            page.wait_for_timeout(80)
            classes = page.get_attribute(f'#builder-grid .bcell[data-cell="{cell}"]', "class") or ""
            print(tool, "->", classes)
            if f"tone-{tool}" not in classes:
                failures.append(f"{tool} did not land on {cell}: {classes!r}")
        page.click('#builder-tools .tool[data-tool="erase"]')
        page.click('#builder-grid .bcell[data-cell="17,5"]')
        page.wait_for_timeout(80)
        classes = page.get_attribute('#builder-grid .bcell[data-cell="17,5"]', "class") or ""
        if "tone-pallet" in classes:
            failures.append("erase did not clear the pallet")
        if errors:
            failures.extend(f"page error: {error}" for error in errors)
        browser.close()
    for failure in failures:
        print("FAIL", failure)
    print("builder props check", "PASS" if not failures else f"FAIL ({len(failures)})")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
