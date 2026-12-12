import atexit
import os
import shutil
import tempfile

import pytest

_test_data_dir = tempfile.mkdtemp(prefix="researchiq-tests-")
os.environ["DATA_DIR"] = _test_data_dir
os.environ["DATABASE_URL"] = ""
os.environ["GEMINI_API_KEY"] = ""
atexit.register(shutil.rmtree, _test_data_dir, ignore_errors=True)

from app.config import settings


@pytest.fixture(autouse=True)
def disable_external_gemini_calls(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
