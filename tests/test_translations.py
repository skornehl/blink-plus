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


if __name__ == "__main__":
    unittest.main()
