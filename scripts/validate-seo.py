#!/usr/bin/env python3
"""Validate Student DZ SEO metadata, description quality, sitemap and robots."""

from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://imadtbn.github.io/student-dz/"
BASE_PATH = "/student-dz/"
SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
MIN_DESCRIPTION_LENGTH = 140
MAX_DESCRIPTION_LENGTH = 160
NEAR_DUPLICATE_THRESHOLD = 0.92
EXCLUDED_PAGES = {
    "pages/favorites.html": "indexing intent is not defined; personal local-storage page",
}
PLACEHOLDER_PAGES = {"pages/cookies.html", "pages/disclaimer.html", "pages/terms.html"}
VERIFICATION_PAGES = {"google4e08a8803a39e9f9.html"}
STOP_WORDS = {
    "في", "من", "على", "إلى", "عن", "مع", "هذا", "هذه", "ذلك", "تلك",
    "هو", "هي", "كل", "أو", "ثم", "كما", "بين", "عبر", "لدى", "بعد",
    "قبل", "حتى", "عند", "يمكن", "لـ", "و", "the", "and", "for", "with",
    "from", "your", "you", "are", "this", "that", "into", "using",
}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[tuple[str, str], list[str]] = {}
        self.canonicals: list[str] = []
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self.body_parts: list[str] = []
        self.in_title = False
        self.in_h1 = False
        self.in_body = False
        self.skip_depth = 0
        self.has_head = False
        self.robots: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): (value or "") for key, value in attrs}
        tag = tag.lower()
        if tag == "head":
            self.has_head = True
        elif tag == "title":
            self.in_title = True
        elif tag == "body":
            self.in_body = True
        elif tag == "h1":
            self.in_h1 = True
        elif tag in {"script", "style", "noscript", "svg", "nav", "footer"}:
            self.skip_depth += 1
        elif tag == "link" and "canonical" in values.get("rel", "").lower().split():
            self.canonicals.append(values.get("href", "").strip())
        elif tag == "meta":
            key = values.get("property") or values.get("name")
            attr = "property" if values.get("property") else "name"
            if key:
                self.meta.setdefault((attr, key.lower()), []).append(values.get("content", "").strip())
            if values.get("name", "").lower() == "robots":
                self.robots.append(values.get("content", "").strip().lower())

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        elif tag == "h1":
            self.in_h1 = False
        elif tag == "body":
            self.in_body = False
        elif tag in {"script", "style", "noscript", "svg", "nav", "footer"} and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        if self.skip_depth:
            return
        if self.in_h1:
            self.h1_parts.append(data)
        if self.in_body:
            self.body_parts.append(data)


def normalized(value: str) -> str:
    value = html.unescape(value)
    value = unicodedata.normalize("NFKC", value)
    value = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", value)
    value = value.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    return " ".join(value.casefold().split())


def tokens(value: str) -> list[str]:
    value = normalized(value)
    found = re.findall(r"[a-z0-9]+|[\u0621-\u064A]{3,}", value)
    return [word for word in found if word not in STOP_WORDS and len(word) > 2]


def description_quality(description: str, title: str, h1: str, body: str) -> list[str]:
    issues: list[str] = []
    clean = normalized(description)
    length = len(description.strip())

    if not clean:
        return ["description is empty"]
    if length < MIN_DESCRIPTION_LENGTH or length > MAX_DESCRIPTION_LENGTH:
        issues.append(
            f"description length is {length}; expected {MIN_DESCRIPTION_LENGTH}-{MAX_DESCRIPTION_LENGTH} characters"
        )

    if any(marker in description for marker in ("\ufffd", "Ã", "Â", "â€", "ï»¿")):
        issues.append("description contains suspicious character encoding")

    words = tokens(description)
    counts = Counter(words)
    stuffed = [word for word, count in counts.items() if count >= 4 or count / max(len(words), 1) > 0.25]
    if stuffed:
        issues.append("possible keyword stuffing: " + ", ".join(sorted(stuffed)))

    content_words = set(tokens(title + " " + h1 + " " + body[:12000]))
    desc_words = set(words)
    overlap = desc_words & content_words
    if len(overlap) < 2:
        issues.append("description has insufficient lexical relevance to page title, H1 and visible content")

    return issues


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


def validate_page(path: Path) -> tuple[list[str], list[str], dict | None]:
    errors: list[str] = []
    warnings: list[str] = []
    rel = path.relative_to(ROOT).as_posix()
    source = path.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(source)
    parser.close()

    if not parser.has_head:
        if rel in PLACEHOLDER_PAGES:
            warnings.append(f"{rel}: empty placeholder file; skipped")
        elif rel in VERIFICATION_PAGES:
            warnings.append(f"{rel}: verification token file; SEO checks skipped")
        else:
            errors.append(f"{rel}: missing <head> element")
        return errors, warnings, None

    is_noindex = any("noindex" in value for value in parser.robots)
    if rel in EXCLUDED_PAGES:
        warnings.append(f"{rel}: description quality checks skipped ({EXCLUDED_PAGES[rel]})")
    elif is_noindex:
        warnings.append(f"{rel}: non-indexable page; description quality checks skipped")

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

    if rel in {"404.html", "offline.html"} and not is_noindex:
        errors.append(f"{rel}: expected robots noindex directive")

    quality_issues: list[str] = []
    if not is_noindex and rel not in EXCLUDED_PAGES:
        quality_issues = description_quality(
            description,
            "".join(parser.title_parts),
            "".join(parser.h1_parts),
            " ".join(parser.body_parts),
        )
        for issue in quality_issues:
            errors.append(f"{rel}: {issue}")

    record = {
        "path": rel,
        "indexable": not is_noindex and rel not in EXCLUDED_PAGES,
        "description_length": len(description),
        "description": description,
        "quality_issues": quality_issues,
    }
    return errors, warnings, record


def validate_description_uniqueness(records: list[dict]) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    by_description: dict[str, list[str]] = {}
    for record in records:
        if not record["indexable"]:
            continue
        key = normalized(record["description"])
        by_description.setdefault(key, []).append(record["path"])

    for paths in by_description.values():
        if len(paths) > 1:
            errors.append("duplicate meta description used by indexable pages: " + ", ".join(paths))

    unique = [record for record in records if record["indexable"] and normalized(record["description"])]
    for index, first in enumerate(unique):
        first_text = normalized(first["description"])
        for second in unique[index + 1:]:
            second_text = normalized(second["description"])
            ratio = difflib.SequenceMatcher(None, first_text, second_text).ratio()
            if ratio >= NEAR_DUPLICATE_THRESHOLD and first_text != second_text:
                warnings.append(
                    f"near-duplicate descriptions ({ratio:.2f}): {first['path']} <> {second['path']}"
                )
    return errors, warnings


def missing_sitemap_pages(indexable_files: set[str], sitemap_files: set[str]) -> list[str]:
    return sorted(indexable_files - sitemap_files)


def validate_sitemap(html_files: set[str], indexable_files: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    try:
        root = ET.parse(ROOT / "sitemap.xml").getroot()
    except (ET.ParseError, OSError) as exc:
        return [f"sitemap.xml: invalid or unreadable XML: {exc}"]

    entries = root.findall("sm:url", SITEMAP_NS)
    if not entries:
        errors.append("sitemap.xml: no <url> entries found")

    seen: set[str] = set()
    mapped_pages: set[str] = set()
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
        else:
            mapped_pages.add(target.relative_to(ROOT).as_posix())

        if loc.endswith(("/404.html", "/offline.html", "/search.html")):
            errors.append(f"sitemap.xml: non-indexable utility page must not be listed: {loc}")

        lastmod = entry.find("sm:lastmod", SITEMAP_NS)
        if lastmod is not None and (lastmod.text or "").strip():
            try:
                date.fromisoformat((lastmod.text or "").strip())
            except ValueError:
                errors.append(f"sitemap.xml: invalid lastmod date for {loc}")

    if indexable_files is not None:
        for missing in missing_sitemap_pages(indexable_files, mapped_pages):
            errors.append(f"sitemap.xml: indexable page is missing from sitemap: {missing}")

    return errors


def main() -> int:
    cli = argparse.ArgumentParser(description="Validate Student DZ SEO quality.")
    cli.add_argument("--report", help="Optional JSON report output path.")
    args = cli.parse_args()

    errors: list[str] = []
    warnings: list[str] = []
    records: list[dict] = []
    html_paths = sorted(path for path in ROOT.rglob("*.html") if ".git" not in path.parts)
    html_files = {path.relative_to(ROOT).as_posix() for path in html_paths}

    for path in html_paths:
        page_errors, page_warnings, record = validate_page(path)
        errors.extend(page_errors)
        warnings.extend(page_warnings)
        if record:
            records.append(record)

    duplicate_errors, duplicate_warnings = validate_description_uniqueness(records)
    errors.extend(duplicate_errors)
    warnings.extend(duplicate_warnings)
    indexable_files = {record["path"] for record in records if record["indexable"]}
    errors.extend(validate_sitemap(html_files, indexable_files))

    robots_path = ROOT / "robots.txt"
    if not robots_path.is_file():
        errors.append("robots.txt: file is missing")
    elif SITE + "sitemap.xml" not in robots_path.read_text(encoding="utf-8"):
        errors.append(f"robots.txt: missing Sitemap directive for {SITE}sitemap.xml")

    indexable = [record for record in records if record["indexable"]]
    report = {
        "status": "FAILED" if errors else "PASSED",
        "html_files_scanned": len(html_paths),
        "indexable_pages_checked": len(indexable),
        "excluded_pages": len(records) - len(indexable),
        "unique_descriptions": len({normalized(record["description"]) for record in indexable}),
        "near_duplicate_threshold": NEAR_DUPLICATE_THRESHOLD,
        "description_length_range": [MIN_DESCRIPTION_LENGTH, MAX_DESCRIPTION_LENGTH],
        "warnings": warnings,
        "errors": errors,
        "pages": records,
    }

    print(f"HTML files scanned: {len(html_paths)}")
    print(f"Indexable pages checked: {len(indexable)}")
    print(f"Excluded pages: {len(records) - len(indexable)}")
    print(f"Warnings: {len(warnings)}")
    for warning in warnings:
        print(f"WARNING: {warning}")
    print(f"Errors: {len(errors)}")
    for error in errors:
        print(f"ERROR: {error}")

    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"JSON report written: {report_path}")

    if errors:
        print("SEO description quality validation FAILED.")
        return 1
    print("SEO description quality validation PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
