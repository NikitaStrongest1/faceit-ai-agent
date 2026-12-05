import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Старые ручные скрипты с input() и реальными запросами, не pytest-тесты
collect_ignore = [
    "test_browser_demo_download.py",
    "test_db_check.py",
    "test_faceit.py",
    "test_faceit_import.py",
    "test_match_stats.py",
]


@pytest.fixture
def match_fixture():
    return json.loads((Path(__file__).parent / "fixtures" / "match_stats.json").read_text("utf-8"))
