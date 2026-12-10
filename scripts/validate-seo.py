#!/usr/bin/env python3
"""Validate Student DZ SEO metadata and sitemap using only the Python standard library."""

from __future__ import annotations

import html
import sys
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://imadtbn.github.io/student-dz/"
BASE_PATH = "/student-dz/"
SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
EXPECTED_META = (
    ("property", "og:title"), ("property", "og:description"),
    ("property", "og:url"), ("property", "og:image"),
    ("property", "og:site_name"), ("property", "og:locale"),
    ("property", "og:type"), ("property", "og:image:secure_url"),
    ("property", "og:image:type"), ("property", "og:image:width"),
    ("property", "og:image:height"), ("name", "twitter:card"),
    ("name", "twitter:url"), ("name", "twitter:title"),
    ("name", "twitter:description"), ("name", "twitter:image"),
)
PLACEHOLDER_PAGES = {"pages/cookies.html", "pages/disclaimer.html", "pages/terms.html"}
VERIFICATION_PAGES = {"google4e08a8803a39e9f9.html"}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[tuple[str, str], list[str]] = {}
        self.canonicals: list[str] = []
        self.title_parts: list[str] = []
        self.in_title = False
        self.has_head = False
        self.robots: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): (value or "") for key, value in attrs}
        tag = tag.lower()
        if tag == "head":
            self.has_head = True
        elif tag == "title":
            self.in_title = True
        elif tag == "link" and "canonical" in values.get("rel", "").lower().split():
            self.canonicals.append(values.get("href", "").strip())
        elif tag == "meta":
            key = values.get("property") or values.get("name")
            attr = "property" if values.get("property") else "name"
            if key:
                self.meta.setdefault((attr, key.lower()), []).append(values.get("content", "").strip())
            if values.get("name", "").lower() == "robots":
                self.robots.append(values.get("content", "").strip().lower())

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)


def normalized(value: str) -> str:
    return " ".join(html.unescape(value).split())


def local_file_for_url(url: str) -> Path | None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or parsed.netloc != "imadtbn.github.io":
        return None
    if not parsed.path.startswith(BASE_PATH):
        return None
    relative = unquote(parsed.path[len(BASE_PATH):])
    if not relative or relative.endswith("/"):
        relative += "index.html"
    return ROOT / relative


def validate_page(path: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    rel = path.relative_to(ROOT).as_posix()
    source = path.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(source)
    parser.close()

    if not parser.has_head:
        if rel in PLACEHOLDER_PAGES:
            warnings.append(f"{rel}: placeholder file is empty or has no HTML head; skipped")
        elif rel in VERIFICATION_PAGES:
            warnings.append(f"{rel}: verification token file; SEO checks skipped")
        else:
            errors.append(f"{rel}: missing <head> element")
        return errors, warnings

    def one(attr: str, key: str) -> str:
        values = parser.meta.get((attr, key), [])
        if len(values) != 1:
            errors.append(f"{rel}: expected exactly one {attr}='{key}' tag; found {len(values)}")
            return values[0] if values else ""
        if not values[0]:
            errors.append(f"{rel}: {attr}='{key}' has an empty content value")
        return values[0]

    title = normalized("".join(parser.title_parts))
    if not title:
        errors.append(f"{rel}: missing or empty <title>")

    description = one("name", "description")
    if len(parser.canonicals) != 1:
        errors.append(f"{rel}: expected exactly one canonical link; found {len(parser.canonicals)}")
    canonical = parser.canonicals[0] if parser.canonicals else ""

    og_title = one("property", "og:title")
    og_description = one("property", "og:description")
    og_url = one("property", "og:url")
    og_image = one("property", "og:image")
    one("property", "og:site_name")
    one("property", "og:locale")
    one("property", "og:type")
    one("property", "og:image:secure_url")
    one("property", "og:image:type")
    image_width = one("property", "og:image:width")
    image_height = one("property", "og:image:height")

    twitter_card = one("name", "twitter:card")
    twitter_url = one("name", "twitter:url")
    twitter_title = one("name", "twitter:title")
    twitter_description = one("name", "twitter:description")
    twitter_image = one("name", "twitter:image")

    if canonical:
        parsed = urlparse(canonical)
        if parsed.scheme != "https" or parsed.netloc != "imadtbn.github.io" or not parsed.path.startswith(BASE_PATH):
            errors.append(f"{rel}: canonical is outside the HTTPS Student DZ site: {canonical}")
        target = local_file_for_url(canonical)
        if target is None or not target.is_file():
            errors.append(f"{rel}: canonical target does not map to a repository file: {canonical}")
        if og_url and og_url.rstrip("/") != canonical.rstrip("/"):
            errors.append(f"{rel}: og:url does not match canonical")
        if twitter_url and twitter_url.rstrip("/") != canonical.rstrip("/"):
            errors.append(f"{rel}: twitter:url does not match canonical")

    if title and og_title and normalized(title) != normalized(og_title):
        errors.append(f"{rel}: og:title does not match <title>")
    if title and twitter_title and normalized(title) != normalized(twitter_title):
        errors.append(f"{rel}: twitter:title does not match <title>")
    if description and og_description and normalized(description) != normalized(og_description):
        errors.append(f"{rel}: og:description does not match meta description")
    if description and twitter_description and normalized(description) != normalized(twitter_description):
        errors.append(f"{rel}: twitter:description does not match meta description")
    if og_image and twitter_image and og_image != twitter_image:
        errors.append(f"{rel}: twitter:image does not match og:image")
    if twitter_card and twitter_card != "summary_large_image":
        errors.append(f"{rel}: twitter:card should be summary_large_image")
    if image_width and image_width != "1200":
        errors.append(f"{rel}: og:image:width should be 1200")
    if image_height and image_height != "630":
        errors.append(f"{rel}: og:image:height should be 630")

    if og_image:
        image_target = local_file_for_url(urljoin(SITE, og_image))
        if image_target is not None and not image_target.is_file():
            errors.append(f"{rel}: og:image file does not exist: {og_image}")

    if rel in {"404.html", "offline.html"} and not any("noindex" in value for value in parser.robots):
        errors.append(f"{rel}: expected robots noindex directive")

    return errors, warnings


def validate_sitemap(html_files: set[str]) -> list[str]:
    errors: list[str] = []
    try:
        root = ET.parse(ROOT / "sitemap.xml").getroot()
    except (ET.ParseError, OSError) as exc:
        return [f"sitemap.xml: invalid or unreadable XML: {exc}"]

    entries = root.findall("sm:url", SITEMAP_NS)
    if not entries:
        errors.append("sitemap.xml: no <url> entries found")

    seen: set[str] = set()
    for entry in entries:
        loc_node = entry.find("sm:loc", SITEMAP_NS)
        if loc_node is None or not (loc_node.text or "").strip():
            errors.append("sitemap.xml: found an entry without <loc>")
            continue
        loc = (loc_node.text or "").strip()
        if loc in seen:
            errors.append(f"sitemap.xml: duplicate URL: {loc}")
        seen.add(loc)

        target = local_file_for_url(loc)
        if target is None:
            errors.append(f"sitemap.xml: URL is outside Student DZ: {loc}")
        elif not target.is_file():
            errors.append(f"sitemap.xml: URL has no matching local file: {loc}")
        elif target.relative_to(ROOT).as_posix() not in html_files:
            errors.append(f"sitemap.xml: URL does not point to an HTML page: {loc}")

        if loc.endswith(("/404.html", "/offline.html")):
            errors.append(f"sitemap.xml: non-indexable utility page must not be listed: {loc}")

        lastmod = entry.find("sm:lastmod", SITEMAP_NS)
        if lastmod is not None and (lastmod.text or "").strip():
            try:
                date.fromisoformat((lastmod.text or "").strip())
            except ValueError:
                errors.append(f"sitemap.xml: invalid lastmod date for {loc}")

    return errors


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []
    html_paths = sorted(path for path in ROOT.rglob("*.html") if ".git" not in path.parts)
    html_files = {path.relative_to(ROOT).as_posix() for path in html_paths}

    for path in html_paths:
        page_errors, page_warnings = validate_page(path)
        errors.extend(page_errors)
        warnings.extend(page_warnings)

    errors.extend(validate_sitemap(html_files))

    robots_path = ROOT / "robots.txt"
    if not robots_path.is_file():
        errors.append("robots.txt: file is missing")
    elif SITE + "sitemap.xml" not in robots_path.read_text(encoding="utf-8"):
        errors.append(f"robots.txt: missing Sitemap directive for {SITE}sitemap.xml")

    print(f"Checked {len(html_paths)} HTML files.")
    print(f"Warnings: {len(warnings)}")
    for warning in warnings:
        print(f"WARNING: {warning}")
    print(f"Errors: {len(errors)}")
    for error in errors:
        print(f"ERROR: {error}")

    if errors:
        print("SEO quality validation FAILED.")
        return 1
    print("SEO quality validation PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
