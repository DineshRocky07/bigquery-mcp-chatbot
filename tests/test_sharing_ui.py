"""Streamlit is an optional dependency for CLI-only installations."""
import os
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest = None


@unittest.skipIf(AppTest is None, "Install requirements-ui.txt for UI checks")
class TestGeminiSharing(unittest.TestCase):
    def test_sharing_is_optional_and_resets(self):
        with patch("v2.catalog.Catalog") as catalog, patch("dotenv.dotenv_values", return_value={}), \
                patch.dict(os.environ, BQ_PORTFOLIO_ONLY="false", GOOGLE_API_KEY="offline",
                           MODEL_NAME="gemini/offline", GCP_PROJECT_ID="sample-project",
                           BQ_DATASET_ID="people"):
            client = catalog.return_value
            client.projects.return_value = ["sample-project"]
            client.datasets.return_value = ["people", "sales"]
            client.tables.return_value = {"employee": "TABLE"}
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                                    default_timeout=35).run()
            self.assertFalse(app.exception)
            self.assertTrue(app.toggle[0].disabled)
            self.assertFalse(app.toggle[0].value)
            next(b for b in app.button if b.label == "Connect Google Cloud").click().run()
            self.assertFalse(app.toggle[0].disabled)
            self.assertTrue(app.chat_input[0].disabled)
            self.assertFalse(next(b for b in app.button if b.label == "List tables").disabled)
            app.toggle[0].set_value(True).run()
            self.assertFalse(app.chat_input[0].disabled)
            app.toggle[0].set_value(False).run()
            self.assertTrue(app.chat_input[0].disabled)
            app.toggle[0].set_value(True).run()
            next(s for s in app.selectbox if s.label == "Dataset").select_index(1).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.toggle[0].value)
            self.assertTrue(app.chat_input[0].disabled)
