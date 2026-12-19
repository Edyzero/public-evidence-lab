import json
import os
from pathlib import Path

import pytest

from public_evidence_lab.local_model import LocalModel
from public_evidence_lab.retrieval import SentenceEncoder, verify_model_ledger
from public_evidence_lab.schemas import LabError, Request
from public_evidence_lab.service import Lab


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com",
        "http://localhost:11434",
        "http://127.0.0.1:11434@evil.example",
        "http://127.0.0.1:11434/path",
    ],
)
def test_external_model_urls_rejected(tmp_path, url):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"url": url, "model": "unused", "ledger": "absent.json"}))
    with pytest.raises(LabError, match="MODEL_NOT_AVAILABLE"):
        LocalModel(path)


def test_missing_model_files_and_license_fail_closed(tmp_path):
    with pytest.raises(LabError, match="MODEL_NOT_AVAILABLE"):
        verify_model_ledger(tmp_path / "missing.json", "generation")
    with pytest.raises(LabError, match="MODEL_NOT_AVAILABLE"):
        SentenceEncoder(tmp_path / "missing", tmp_path / "missing.json")


@pytest.mark.local_model
def test_real_local_model_opt_in(tmp_path):
    config = os.environ.get("EVIDENCE_LAB_MODEL_CONFIG")
    if not config:
        pytest.skip("NOT_TESTED: no explicitly selected verified local runtime/checkpoint")
    model = LocalModel(Path(config))
    lab = Lab(tmp_path / "state", model=model)
    result = lab.ask(Request(query="What is beacon batch limit?", generation="local-model"))
    assert result["status"] in {"OK", "ABSTAIN", "CONFLICT"}
    assert result["generation"] == "local-model"
    assert result["review_state"] == "PENDING"
    assert result["answer"]["kind"] == "local-model"
