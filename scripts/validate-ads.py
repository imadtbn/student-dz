#!/usr/bin/env python3
"""Static regression checks for Student DZ AdSense integration."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
errors: list[str] = []
tool_pages = sorted((ROOT / "tools").glob("*.html"))

if not tool_pages:
    errors.append("No tool HTML pages were found.")

for page in tool_pages:
    html = page.read_text(encoding="utf-8")
    config_tags = re.findall(
        r'<script\\b[^>]*src=["\\'][^"\\']*/assets/js/config\\.js["\\'][^>]*>',
        html,
        flags=re.IGNORECASE,
    )
    if len(config_tags) != 1:
        errors.append(f"{page.relative_to(ROOT)}: expected exactly one shared config.js include, found {len(config_tags)}.")

    manual_markers = (
        r"adsbygoogle",
        r"pagead2\\.googlesyndication\\.com/pagead/js/adsbygoogle\\.js",
        r"data-ad-slot",
        r"ads-container",
    )
    for marker in manual_markers:
        if re.search(marker, html, flags=re.IGNORECASE):
            errors.append(f"{page.relative_to(ROOT)}: manual AdSense markup found ({marker}); use the shared loader only.")
            break

directory_page = ROOT / "categories" / "tools.html"
if directory_page.exists():
    html = directory_page.read_text(encoding="utf-8")
    count = len(re.findall(
        r'<script\\b[^>]*src=["\\'][^"\\']*/assets/js/config\\.js["\\'][^>]*>',
        html,
        flags=re.IGNORECASE,
    ))
    if count != 1:
        errors.append("categories/tools.html: expected exactly one shared config.js include.")

try:
    settings = json.loads((ROOT / "data" / "settings.json").read_text(encoding="utf-8"))
    ads = settings.get("ads", {})
    tool_slot = ads.get("slots", {}).get("tool", {})
    if ads.get("enabled") is not True:
        errors.append("data/settings.json: AdSense must remain enabled.")
    if not ads.get("publisherId"):
        errors.append("data/settings.json: publisherId is missing.")
    if not tool_slot.get("id"):
        errors.append("data/settings.json: tool ad slot ID is missing.")
    if tool_slot.get("fullWidthResponsive") is not True:
        errors.append("data/settings.json: tool slot must use fullWidthResponsive=true.")
except (OSError, json.JSONDecodeError) as exc:
    errors.append(f"Could not validate data/settings.json: {exc}")

loader = (ROOT / "assets" / "js" / "config.js").read_text(encoding="utf-8")
for marker, message in (
    ("function loadGlobalAds()", "shared AdSense loader is missing."),
    ("if (!wrapper) return;", "lazy loader must safely handle missing ad placement."),
    ("new IntersectionObserver", "ads must use lazy loading."),
    ("script.dataset.overlays = 'bottom';", "Auto Ads overlay placement must remain bottom-only."),
):
    if marker not in loader:
        errors.append(f"assets/js/config.js: {message}")

css = (ROOT / "assets" / "css" / "ads.css").read_text(encoding="utf-8")
for marker, message in (
    (".dz-ad-container", "shared ad container styles are missing."),
    ("max-width: 100%", "ad width must be constrained to the viewport."),
    ("min-height:", "ad space must be reserved to reduce layout shift."),
):
    if marker not in css:
        errors.append(f"assets/css/ads.css: {message}")

if errors:
    print("AdSense validation failed:")
    for error in errors:
        print(f"- {error}")
    sys.exit(1)

print(f"AdSense validation passed: {len(tool_pages)} tool pages and the tools directory use the shared single-unit integration.")
