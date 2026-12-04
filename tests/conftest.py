"""Testler gerçek depoya dokunmaz: geçici bir depolama klasörü ve LLM'siz mod kullanılır."""
import os
import tempfile

os.environ["ORP_STORAGE"] = tempfile.mkdtemp(prefix="orp_test_")
os.environ["ORP_LLM_PROVIDER"] = "none"
os.environ["ORP_ADMIN_TOKEN"] = "test-admin"

import pytest  # noqa: E402

from orp.config import DATA_RAW  # noqa: E402


def pytest_collection_modifyitems(config, items):
    if not (DATA_RAW / "predictive_maintenance.csv").exists():
        skip = pytest.mark.skip(reason="Önce veri indirilmeli: python -m orp kur")
        for item in items:
            item.add_marker(skip)
