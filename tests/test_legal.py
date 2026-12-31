from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import config
from ui.legal import read_documents


class LegalTests(unittest.TestCase):
    def test_documents_are_bundled_and_describe_current_app(self):
        documents = dict(read_documents())
        self.assertEqual(set(documents), {"Privacy Policy", "Terms & Conditions"})
        privacy = documents["Privacy Policy"]
        terms = documents["Terms & Conditions"]
        for disclosure in ("logs/chat.txt", "plaintext", "Ask Groq",
                           "Test connection", "18 or older", "Clear history",
                           "https://groq.com/privacy-policy"):
            self.assertIn(disclosure, privacy)
        self.assertIn("18", terms)
        self.assertIn("applicable law", terms)
        self.assertIn("https://prathmesh-pm7.vercel.app/", terms)

    def test_reads_only_bundled_documents(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "PRIVACY.md").write_text("private policy text", encoding="utf-8")
            (folder / "TERMS.md").write_text("terms", encoding="utf-8")
            (folder / ".env").write_text("GROQ_API_KEY=synthetic", encoding="utf-8")
            with patch.object(config, "BUNDLE_FOLDER", folder):
                self.assertEqual(read_documents(),
                                 [("Privacy Policy", "private policy text"),
                                  ("Terms & Conditions", "terms")])


if __name__ == "__main__":
    unittest.main()
