"""Translation catalog completeness and firmware-safe locale payloads."""
import importlib.util
import json
import re
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "orbdeck"
LANGUAGES = ("en", "de", "fr", "es", "it", "nl", "pl")
PLACEHOLDER = re.compile(r"\{[a-zA-Z_][a-zA-Z_0-9]*\}")


def load(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate translation key: {key}")
            result[key] = value
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def flatten(value, prefix=()):
    if isinstance(value, dict):
        return {key: v for k, item in value.items()
                for key, v in flatten(item, prefix + (k,)).items()}
    return {prefix: value}


class TranslationTest(unittest.TestCase):
    def test_version_metadata_and_cache_keys(self):
        manifest = load(ROOT / "manifest.json")
        version = (ROOT.parents[1] / "VERSION").read_text().strip()
        self.assertEqual(manifest["version"], version)
        display = re.sub(r"(b|rc)([0-9]+)$",
                         lambda m: ("-beta." if m[1] == "b" else "-rc.") + m[2], version)
        self.assertIn(f'VERSION = "{display}"', (ROOT / "editor.py").read_text())
        self.assertIn(f'DESIGNER_TRANSLATION_VERSION="{display}"',
                      (ROOT / "frontend/editor.js").read_text())

    def test_native_and_designer_catalog_parity(self):
        for dir_path in (ROOT / "translations", ROOT / "frontend" / "locales"):
            source = flatten(load(dir_path / "en.json"))
            for language in LANGUAGES:
                translated = flatten(load(dir_path / f"{language}.json"))
                self.assertEqual(source.keys(), translated.keys(), language)
                for key in source:
                    self.assertIsInstance(translated[key], str)
                    self.assertTrue(translated[key].strip(), (language, key))
                    self.assertEqual(sorted(PLACEHOLDER.findall(source[key])),
                                     sorted(PLACEHOLDER.findall(translated[key])),
                                     (language, key))
        self.assertEqual(load(ROOT / "strings.json"), load(ROOT / "translations/en.json"))

    def test_designer_literal_keys_covered(self):
        text = (ROOT / "frontend/editor.js").read_text(encoding="utf-8")
        catalog = load(ROOT / "frontend/locales/en.json")
        for literal in re.findall(r'\b(?:tr|t)\(("(?:[^"\\]|\\.)*")', text):
            key = json.loads(literal)
            self.assertIn(key, catalog, key)
        self.assertTrue(all(k == v for k, v in catalog.items()))

    def test_physical_date_locale_bounds(self):
        spec = importlib.util.spec_from_file_location("date_widget", ROOT / "date_widget.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for language in LANGUAGES:
            self.assertEqual(len(module.WEEKDAYS[language]), 7)
            self.assertEqual(len(module.MONTHS[language]), 12)
            for day in range(1, 8):
                fields = module.date_fields(date(2026, 12, day), "auto", language + "-XX")
                self.assertLessEqual(len(fields["label"]), 10)
                self.assertEqual(fields["label"], module.WEEKDAYS[language][date(2026, 12, day).weekday()])
            for month in range(1, 13):
                fields = module.month_fields(date(2026, month, 1), "auto", language)
                self.assertLessEqual(len(fields["label"]), 10)
                self.assertLessEqual(len(fields["unit"]), 7)
        self.assertEqual(module.date_fields(date(2026, 12, 1), "auto", "ja")["label"], "TUESDAY")
        self.assertEqual(module.date_fields(date(2026, 12, 1), "en", "de")["label"], "TUESDAY")


if __name__ == "__main__":
    unittest.main()
