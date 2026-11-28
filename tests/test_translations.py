"""Translation file tests; run with python -m unittest discover -s tests -v."""

import json
from pathlib import Path
import re
import unittest

TRANSLATIONS = Path(__file__).parents[1] / "custom_components" / "blink_plus" / "translations"
PLACEHOLDER = re.compile(r"{[^{}]*}")


def flatten(node, path=""):
    for key, value in node.items():
        full = f"{path}.{key}" if path else key
        if isinstance(value, dict):
            yield from flatten(value, full)
        else:
            yield full, value


def load(path):
    return dict(flatten(json.loads(path.read_text(encoding="utf-8"))))


class TranslationTests(unittest.TestCase):
    def test_translations_match_english(self):
        """Every translation uses English keys and keeps their placeholders.

        Missing keys are allowed: Home Assistant shows the English text for them.
        """
        english = load(TRANSLATIONS / "en.json")
        others = [path for path in TRANSLATIONS.glob("*.json") if path.name != "en.json"]
        self.assertTrue(others)
        for path in others:
            with self.subTest(language=path.stem):
                translated = load(path)
                self.assertFalse(set(translated) - set(english), "keys not in en.json")
                for key, text in translated.items():
                    self.assertIsInstance(text, str, key)
                    self.assertTrue(text.strip(), key)
                    self.assertEqual(
                        sorted(PLACEHOLDER.findall(text)),
                        sorted(PLACEHOLDER.findall(english[key])),
                        key,
                    )


FRONTEND = TRANSLATIONS.parent / "frontend"
COMPONENT = TRANSLATIONS.parent
# The dashboard code's own text, and the entity names the card shows as readings.
TEXT_SOURCES = [
    FRONTEND / "blink-plus-camera-card.js",
    FRONTEND / "blink-plus-panel.js",
    FRONTEND / "blink-plus-ptt.js",
    COMPONENT / "sensor.py",
    COMPONENT / "binary_sensor.py",
]
TRANSLATED_CALL = re.compile(r'\b(?:tr\([^,()]+,|this\.t\()\s*"((?:[^"\\]|\\.)*)"')


def dashboard_translations():
    source = (FRONTEND / "blink-plus-i18n.js").read_text(encoding="utf-8")
    block = source.split("/* BEGIN TRANSLATIONS */")[1].split("/* END TRANSLATIONS */")[0]
    return json.loads(block)


class DashboardTranslationTests(unittest.TestCase):
    """The card, sidebar page and talk button: blink-plus-i18n.js, keyed by the English text."""

    def test_every_language_has_the_same_text(self):
        tables = dashboard_translations()
        self.assertIn("de", tables)
        self.assertIn("fr", tables)
        keys = set(tables["de"])
        for language, table in tables.items():
            with self.subTest(language=language):
                self.assertEqual(set(table), keys)
                for english, text in table.items():
                    self.assertIsInstance(text, str, english)
                    self.assertTrue(text.strip(), english)
                    self.assertEqual(
                        sorted(PLACEHOLDER.findall(text)),
                        sorted(PLACEHOLDER.findall(english)),
                        english,
                    )

    def test_text_in_the_code_is_translated_and_nothing_is_left_over(self):
        tables = dashboard_translations()
        sources = "\n".join(path.read_text(encoding="utf-8") for path in TEXT_SOURCES)
        called = set(TRANSLATED_CALL.findall(sources))
        self.assertGreater(len(called), 20)
        for language, table in tables.items():
            with self.subTest(language=language):
                # Every text passed to tr()/this.t() as a literal has a translation ...
                self.assertFalse(called - set(table), "used in the code, not translated")
                # ... and every translated text still exists in the code.
                gone = [english for english in table if json.dumps(english, ensure_ascii=False) not in sources]
                self.assertFalse(gone, "translated, no longer in the code")


if __name__ == "__main__":
    unittest.main()
