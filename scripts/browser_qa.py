from __future__ import annotations

import argparse
import json

from playwright.sync_api import sync_playwright


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check report viewport overflow.")
    parser.add_argument("url")
    parser.add_argument("--width", type=int, default=390)
    parser.add_argument("--height", type=int, default=844)
    parser.add_argument("--screenshot")
    parser.add_argument("--selector")
    parser.add_argument("--pdf")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": args.width, "height": args.height})
        page.goto(args.url)
        page.wait_for_load_state("networkidle")
        metrics = page.evaluate(
            """
            () => ({
              innerWidth: window.innerWidth,
              scrollWidth: document.documentElement.scrollWidth,
              offenders: [...document.querySelectorAll('*')]
                .map((element) => {
                  const rect = element.getBoundingClientRect();
                  return {
                    tag: element.tagName,
                    className: typeof element.className === 'string'
                      ? element.className : '',
                    width: Math.round(rect.width),
                    left: Math.round(rect.left),
                    right: Math.round(rect.right),
                    scrollWidth: element.scrollWidth,
                    clientWidth: element.clientWidth,
                    inTableWrap: Boolean(element.closest('.table-wrap')),
                    text: (element.textContent || '').trim().slice(0, 60),
                  };
                })
                .filter((item) => !item.inTableWrap && (
                  item.right > window.innerWidth + 0.5
                  || item.left < -0.5
                  || item.scrollWidth > item.clientWidth + 1
                ))
                .slice(0, 80),
            })
            """
        )
        if args.selector:
            page.locator(args.selector).scroll_into_view_if_needed()
        if args.screenshot:
            page.screenshot(path=args.screenshot)
        if args.pdf:
            page.pdf(
                path=args.pdf,
                landscape=True,
                print_background=True,
                prefer_css_page_size=True,
                display_header_footer=False,
            )
        browser.close()
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
