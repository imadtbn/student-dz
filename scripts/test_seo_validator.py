"""Unit tests for the Student DZ SEO description validator."""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "validate-seo.py"
SPEC = importlib.util.spec_from_file_location("validate_seo", SCRIPT)
SEO = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(SEO)


class DescriptionNormalizationTests(unittest.TestCase):
    def test_normalization_ignores_arabic_diacritics_and_spacing(self):
        self.assertEqual(SEO.normalized("  مُحَرِّك   البحث "), SEO.normalized("محرك البحث"))

    def test_tokens_remove_common_stop_words(self):
        self.assertNotIn("في", SEO.tokens("البحث في الجامعات الجزائرية"))
        self.assertIn("الجامعات", SEO.tokens("البحث في الجامعات الجزائرية"))


class DescriptionQualityTests(unittest.TestCase):
    def test_accepts_relevant_description_in_target_length(self):
        description = (
            "ابحث عن الجامعات الجزائرية حسب الولاية والتخصص، وتصفح معلومات المؤسسات "
            "والكليات وروابطها الرسمية لمساعدتك في اختيار مسارك الجامعي ومتابعة فرص الدراسة."
        )
        self.assertEqual(SEO.description_quality(
            description,
            "دليل الجامعات الجزائرية",
            "ابحث عن الجامعات والكليات",
            "الجامعات الجزائرية حسب الولاية والتخصص ومعلومات المؤسسات والكليات",
        ), [])

    def test_rejects_short_description(self):
        issues = SEO.description_quality("دليل الجامعات الجزائرية", "دليل الجامعات", "الجامعات", "الجامعات")
        self.assertTrue(any("description length" in issue for issue in issues))

    def test_detects_suspicious_encoding(self):
        description = "Ã" + (" وصف الجامعات الجزائرية والتخصصات والكليات والمعلومات الجامعية " * 3)
        issues = SEO.description_quality(description, "الجامعات", "الجامعات", "الجامعات")
        self.assertTrue(any("encoding" in issue for issue in issues))

    def test_detects_keyword_stuffing(self):
        description = ("الجامعات " * 25) + "دليل الجامعات الجزائرية والكليات والتخصصات والمعلومات الجامعية للطلاب."
        issues = SEO.description_quality(description, "الجامعات", "الجامعات", "الجامعات")
        self.assertTrue(any("keyword stuffing" in issue for issue in issues))

    def test_detects_weak_content_relevance(self):
        description = (
            "احسب السعرات الحرارية اليومية ومعدل الأيض والطاقة والبروتين والكربوهيدرات "
            "والدهون للبالغين مع توزيع الوجبات ومتابعة الاحتياج الغذائي اليومي."
        )
        issues = SEO.description_quality(description, "دليل الجامعات", "الجامعات", "الكليات والتخصصات")
        self.assertTrue(any("lexical relevance" in issue for issue in issues))


class UniquenessTests(unittest.TestCase):
    def test_detects_exact_duplicate_descriptions(self):
        shared = "وصف مميز ومناسب لصفحة جامعية"
        records = [
            {"path": "a.html", "indexable": True, "description": shared},
            {"path": "b.html", "indexable": True, "description": shared},
        ]
        errors, _ = SEO.validate_description_uniqueness(records)
        self.assertEqual(len(errors), 1)

    def test_excludes_non_indexable_pages_from_duplicate_check(self):
        shared = "وصف صفحة غير مفهرسة"
        records = [
            {"path": "a.html", "indexable": False, "description": shared},
            {"path": "b.html", "indexable": True, "description": shared},
        ]
        errors, _ = SEO.validate_description_uniqueness(records)
        self.assertEqual(errors, [])



class SitemapCoverageTests(unittest.TestCase):
    def test_detects_indexable_pages_missing_from_sitemap(self):
        missing = SEO.missing_sitemap_pages(
            {"index.html", "tools/countdown.html"},
            {"index.html"},
        )
        self.assertEqual(missing, ["tools/countdown.html"])

    def test_accepts_complete_sitemap_coverage(self):
        missing = SEO.missing_sitemap_pages(
            {"index.html", "tools/countdown.html"},
            {"index.html", "tools/countdown.html"},
        )
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
