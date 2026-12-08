"""Unit tests for scripts/check_repo.py (run: python3 -m unittest discover scripts)."""

import unittest

from check_repo import denylisted_packages


class DenylistTest(unittest.TestCase):
    def test_detects_pep508_variants(self) -> None:
        for dep in [
            '"ultralytics"',
            '"ultralytics>=8.0"',
            '"ultralytics[export]>=8"',
            '"ultralytics!=8.1"',
            '"ultralytics ; python_version>=\'3.10\'"',
            '"ultralytics @ https://example.com/u.whl"',
            "dependencies = [\"fastapi\",\"ultralytics\"]",
        ]:
            with self.subTest(dep=dep):
                self.assertEqual(denylisted_packages(f"dependencies = [{dep}]"), {"ultralytics"})

    def test_detects_pubspec_style(self) -> None:
        self.assertEqual(denylisted_packages("dependencies:\n  itext: ^1.0\n"), {"itext"})

    def test_ignores_comments(self) -> None:
        text = (
            "# ultralytics is AGPL, never add it\n"
            'dependencies = ["fastapi"]  # not ultralytics\n'
        )
        self.assertEqual(denylisted_packages(text), set())

    def test_ignores_similar_names(self) -> None:
        self.assertEqual(denylisted_packages('dependencies = ["ultralytics-thop2", "myfitz"]'), set())


if __name__ == "__main__":
    unittest.main()
