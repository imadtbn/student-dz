"""Unit tests for the Student DZ local-link validator."""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "validate-internal-links.py"
SPEC = importlib.util.spec_from_file_location("validate_internal_links", SCRIPT)
LINKS = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(LINKS)


class LocalTargetTests(unittest.TestCase):
    def test_resolves_relative_asset(self):
        self.assertEqual(
            LINKS.local_target("tools/countdown.html", "../assets/css/main.css"),
            "assets/css/main.css",
        )

    def test_resolves_relative_directory_index(self):
        self.assertEqual(
            LINKS.local_target("tools/maps.html", "../universities/"),
            "universities/index.html",
        )

    def test_resolves_github_pages_absolute_url(self):
        self.assertEqual(
            LINKS.local_target(
                "index.html",
                "https://imadtbn.github.io/student-dz/tools/countdown.html?ref=home",
            ),
            "tools/countdown.html",
        )


    def test_resolves_site_absolute_url_from_nested_page(self):
        self.assertEqual(
            LINKS.local_target(
                "tools/countdown.html",
                "https://imadtbn.github.io/student-dz/tools/countdown.html",
            ),
            "tools/countdown.html",
        )

    def test_ignores_external_url(self):
        self.assertIsNone(LINKS.local_target("index.html", "https://example.com/page"))

    def test_ignores_fragment_only_reference(self):
        self.assertIsNone(LINKS.local_target("index.html", "#content"))

    def test_resolves_query_only_to_current_page(self):
        self.assertEqual(LINKS.local_target("pages/about.html", "?view=full"), "pages/about.html")


if __name__ == "__main__":
    unittest.main()
