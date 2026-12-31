#!/usr/bin/env python3
"""Static integration checks for Student DZ unified search, responsive UI and PWA."""
from __future__ import annotations
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://imadtbn.github.io/student-dz/"
errors: list[str] = []
checks = 0

def check(condition: bool, message: str) -> None:
    global checks
    checks += 1
    if not condition:
        errors.append(message)

class Markup(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.scripts: list[str] = []
        self.styles: list[str] = []
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k.lower(): (v or "") for k, v in attrs}
        if values.get("id"): self.ids.add(values["id"])
        if tag == "a" and values.get("href"): self.links.append(values["href"])
        if tag == "script" and values.get("src"): self.scripts.append(values["src"])
        if tag == "link" and values.get("href"): self.styles.append(values["href"])

def read(relative: str) -> str:
    path = ROOT / relative
    check(path.is_file(), f"Required file missing: {relative}")
    return path.read_text(encoding="utf-8") if path.is_file() else ""

def parse_markup(relative: str) -> tuple[str, Markup]:
    source = read(relative)
    parser = Markup()
    parser.feed(source)
    parser.close()
    return source, parser

# Catalogue integrity and destinations.
try:
    catalogue = json.loads(read("data/search/search-index.json"))
    items = catalogue.get("items", [])
    ids = [item.get("id") for item in items]
    check(catalogue.get("totalItems") == len(items), "Search index totalItems mismatch")
    check(len(ids) == len(set(ids)) and all(ids), "Search index IDs missing or duplicated")
    actual_types: dict[str, int] = {}
    for item in items:
        kind = item.get("type", "")
        actual_types[kind] = actual_types.get(kind, 0) + 1
        check(bool(item.get("title")), f"Search item has no title: {item.get('id')}")
        check(bool(item.get("url")), f"Search item has no URL: {item.get('id')}")
        check(isinstance(item.get("keywords", []), list), f"Invalid keywords: {item.get('id')}")
        target = item.get("url", "")
        parsed = urlparse(target)
        if parsed.scheme in ("http", "https"): continue
        local_path = unquote(parsed.path).lstrip("/")
        if local_path.startswith("student-dz/"): local_path = local_path[len("student-dz/"):]
        if not local_path: local_path = "index.html"
        destination = ROOT / local_path
        check(destination.is_file(), f"Search destination missing: {target}")
        if destination.is_file() and parsed.fragment:
            _, destination_markup = parse_markup(local_path)
            check(parsed.fragment in destination_markup.ids, f"Search anchor missing: {target}")
    check(actual_types == catalogue.get("types"), "Search index type totals mismatch")
except (json.JSONDecodeError, OSError, TypeError) as exc:
    errors.append(f"Search index validation error: {exc}")

try:
    synonyms = json.loads(read("data/search/synonyms.json"))
    groups = synonyms.get("groups", [])
    check(bool(groups), "Synonym groups are empty")
    check(all(isinstance(group, list) and len(group) >= 2 and all(isinstance(x, str) and x.strip() for x in group)
              for group in groups), "Synonym groups contain invalid entries")
except (json.JSONDecodeError, OSError, TypeError) as exc:
    errors.append(f"Synonym data validation error: {exc}")

# Search matching, accessibility and pagination contracts.
search_js = read("assets/js/search.js")
page_js = read("assets/js/search-page.js")
check("data/search/search-index.json" in search_js, "Live search does not load unified index")
check("data/search/synonyms.json" in search_js, "Live search does not load synonyms")
check("legacy sources" in search_js and "if(!unifiedIndexLoaded)" in search_js, "Legacy search fallback missing")
check(all(key in search_js for key in ("ArrowDown", "ArrowUp", "Escape")), "Keyboard navigation incomplete")
check(".slice(0,8)" in search_js, "Live suggestions are not capped at eight")
check("aria-activedescendant" in search_js and "aria-expanded" in search_js, "Live search ARIA state missing")
check("escapeHtml" in page_js, "Search results are not HTML-escaped")
check("pageSize=12" in page_js and "data-page" in page_js, "Search pagination missing")
check("history.replaceState" in page_js and "URLSearchParams" in page_js, "Search state is not reflected in URL")
check("data-page-filter" in page_js, "Search category filters missing")

# Lightweight performance budgets: keep the search path compact.
catalogue_bytes = (ROOT / "data/search/search-index.json").stat().st_size
synonym_bytes = (ROOT / "data/search/synonyms.json").stat().st_size
live_search_bytes = (ROOT / "assets/js/search.js").stat().st_size
search_page_bytes = (ROOT / "assets/js/search-page.js").stat().st_size
check(catalogue_bytes <= 1024 * 1024, f"Search catalogue exceeds 1 MiB: {catalogue_bytes} bytes")
check(synonym_bytes <= 32 * 1024, f"Synonym data exceeds 32 KiB: {synonym_bytes} bytes")
check(live_search_bytes <= 48 * 1024, f"Live search JS exceeds 48 KiB: {live_search_bytes} bytes")
check(search_page_bytes <= 24 * 1024, f"Search page JS exceeds 24 KiB: {search_page_bytes} bytes")

# Search page, RTL, accessibility and local references.
search_html, search_markup = parse_markup("search.html")
check('dir="rtl"' in search_html and 'lang="ar"' in search_html, "Search page is not Arabic RTL")
check('class="search-page-body"' in search_html, "Search page mobile theme scope is missing")
check('name="viewport"' in search_html, "Search page viewport metadata missing")
check("font-awesome" not in search_html.lower(), "Search page still loads the unused Font Awesome stylesheet")
check("display=optional" in search_html, "Search page font loading may cause late font layout shifts")
check('assets/js/config.js" defer' in search_html, "Search page config script is render-blocking")
check("fa-solid" not in page_js, "Search page results still depend on the icon font")
check('id="searchPageInput"' in search_html and 'id="searchPageResults"' in search_html, "Search controls missing")
check('aria-live="polite"' in search_html and 'role="status"' in search_html, "Accessible search status missing")
for asset in ("assets/js/search-page.js", "assets/js/theme.js", "assets/js/search-navigation.js", "assets/js/pwa.js"):
    check(asset in search_markup.scripts, f"Search page does not load {asset}")
for reference in search_markup.links + search_markup.scripts + search_markup.styles:
    parsed = urlparse(urljoin(SITE + "search.html", reference))
    if parsed.scheme not in ("http", "https") or parsed.netloc != "imadtbn.github.io": continue
    path = unquote(parsed.path).removeprefix("/student-dz/") or "index.html"
    check((ROOT / path).is_file(), f"Broken local search-page reference: {reference}")

# Responsive layout and dark theme.
main_css = read("assets/css/main.css")
responsive_css = read("assets/css/responsive.css")
theme_js = read("assets/js/theme.js")
check('[data-theme="dark"]' in main_css, "Dark theme variables missing")
check("setAttribute('data-theme', theme)" in theme_js, "Theme controller does not apply theme")
check("localStorage.setItem('theme'" in theme_js, "Theme preference persistence missing")
config_source = read("assets/js/config.js")
check(config_source.count("window.location.pathname.endsWith('/search.html')") >= 2,
      "Search page is not excluded from ads, feedback and share bundles")
check("'/search.html'" in read("assets/js/config.js"), "Internal noindex search page is not excluded from AdSense")
check("#657476" in main_css, "Search-page muted text contrast override is missing")
check(".search-page-results" in main_css and "min-height: 150px" in main_css,
      "Search results area does not reserve space before data loads")
check(".search-page-empty" in main_css, "Empty search state contrast styling is missing")
check(re.search(r"@media\s*\(\s*max-width\s*:\s*768px\s*\)", main_css + responsive_css) is not None,
      "Mobile breakpoint rules missing")
check(re.search(r"\.search-page-results\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)", main_css) is not None,
      "Search results do not collapse to one column on mobile")
check("overflow-x:auto" in main_css and ".search-page-filters" in main_css,
      "Search filters are not horizontally scrollable on mobile")
check("*{box-sizing:border-box" in main_css.replace(" ", ""), "Global border-box sizing missing")

# PWA manifest and offline search cache.
try:
    manifest = json.loads(read("manifest.webmanifest"))
    check(manifest.get("display") == "standalone", "PWA display mode is not standalone")
    check(manifest.get("dir") == "rtl" and manifest.get("lang") == "ar", "PWA manifest is not Arabic RTL")
    for icon in manifest.get("icons", []):
        icon_path = icon.get("src", "")
        check(bool(icon_path) and (ROOT / icon_path).is_file(), f"PWA icon missing: {icon_path}")
except (json.JSONDecodeError, OSError, TypeError) as exc:
    errors.append(f"PWA manifest validation error: {exc}")

sw = read("sw.js")
check("student-dz-runtime-v11-search-offline" in sw, "PWA cache version was not bumped")
for asset in ("./search.html", "./assets/js/search-page.js", "./assets/js/search-navigation.js", "./assets/js/theme.js",
              "./assets/js/pwa.js", "./data/search/search-index.json", "./data/search/synonyms.json"):
    check(f"'{asset}'" in sw, f"Offline search asset is not precached: {asset}")
check("self.skipWaiting()" in sw and "self.clients.claim()" in sw, "Service worker lifecycle handling missing")
check("networkFirst(request)" in sw and "staticFirst(request)" in sw, "Service worker fetch strategies missing")

print(f"Search quality checks: {checks} assertions")
print(f"Catalogue: {len(items) if 'items' in locals() else 0} entries")
if errors:
    print(f"Failures: {len(errors)}")
    for error in errors: print(f"FAIL: {error}")
    sys.exit(1)
print("PASS: search, links, accessibility, RTL, responsive CSS, dark theme and PWA checks")
