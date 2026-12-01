import json
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture():
    def load(name: str) -> dict:
        return json.loads((FIX / f"{name}.json").read_text())
    return load
