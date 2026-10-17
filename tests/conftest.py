from pathlib import Path

import pytest

from veridx.data.loader import load_cases
from veridx.llm import LLMClient

FIXTURE = Path(__file__).parent / "fixtures" / "sample_cases.json"


@pytest.fixture(scope="session")
def cases():
    return load_cases(FIXTURE)


@pytest.fixture()
def mock_client():
    return LLMClient(mock=True, use_cache=False)
