#!/usr/bin/env python3
"""Validate local href/src references across Student DZ HTML pages."""

from __future__ import annotations

import argparse
import json
import posixpath
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE_HOST = "imadtbn.github.io"
BASE_PATH = "/student-dz/"


class LocalReferenceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.references: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if key.lower() in {"href", "src"} and value:
                self.references.append(value.strip())

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)


def local_target(current_file: str, reference: str) -> str | None:
    """Return a repository-relative local target, or None for external/ignored URLs."""
    value = reference.strip()
    if not value or value.startswith("#"):
        return None

    parsed = urlparse(value)
    if parsed.scheme.lower() in {"mailto", "tel", "javascript", "data", "blob", "sms"}:
        return None

    site_absolute = False
    if parsed.netloc:
        if parsed.netloc.lower() != SITE_HOST or not parsed.path.startswith(BASE_PATH):
            return None
        path = unquote(parsed.path[len(BASE_PATH):])
        site_absolute = True
    elif parsed.path.startswith(BASE_PATH):
        path = unquote(parsed.path[len(BASE_PATH):])
        site_absolute = True
    elif parsed.path.startswith("/"):
        return None
    else:
        path = unquote(parsed.path)

    if not path:
        return current_file
    if path.endswith("/"):
        path += "index.html"
    if site_absolute:
        return posixpath.normpath(path)
    return posixpath.normpath(posixpath.join(posixpath.dirname(current_file), path))


def validate_links() -> tuple[list[str], int, int]:
    html_paths = sorted(ROOT.rglob("*.html"))
    repo_files = {
        path.relative_to(ROOT).as_posix()
        for path in ROOT.rglob("*")
        if path.is_file() and ".git" not in path.parts
    }
    errors: list[str] = []
    checked = 0
    skipped_external = 0

    for page in html_paths:
        relative_page = page.relative_to(ROOT).as_posix()
        parser = LocalReferenceParser()
        parser.feed(page.read_text(encoding="utf-8"))
        parser.close()

        for reference in parser.references:
            target = local_target(relative_page, reference)
            if target is None:
                if reference and not reference.startswith("#"):
                    parsed = urlparse(reference)
                    if parsed.scheme or parsed.netloc:
                        skipped_external += 1
                continue
            checked += 1
            candidates = [target]
            if not posixpath.splitext(target)[1]:
                candidates.append(posixpath.join(target, "index.html"))
            if not any(candidate in repo_files for candidate in candidates):
                errors.append(f"{relative_page}: missing local target '{reference}' -> '{target}'")

    return errors, checked, skipped_external


def main() -> int:
    cli = argparse.ArgumentParser(description="Validate local Student DZ links and assets.")
    cli.add_argument("--report", help="Optional JSON report output path.")
    args = cli.parse_args()

    errors, checked, skipped_external = validate_links()
    html_count = len(list(ROOT.rglob("*.html")))
    report = {
        "status": "FAILED" if errors else "PASSED",
        "html_files_scanned": html_count,
        "local_references_checked": checked,
        "external_references_skipped": skipped_external,
        "errors": errors,
    }

    print(f"HTML files scanned: {html_count}")
    print(f"Local references checked: {checked}")
    print(f"External references skipped: {skipped_external}")
    print(f"Errors: {len(errors)}")
    for error in errors:
        print(f"ERROR: {error}")

    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"JSON report written: {report_path}")

    if errors:
        print("Internal link validation FAILED.")
        return 1
    print("Internal link validation PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
