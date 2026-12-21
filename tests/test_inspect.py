import copy
import json
from pathlib import Path

import pytest

from demo import demo
from ratchet.report import export, replay, verify

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "scripted.jsonl"


def test_real_inspect_round_trip(tmp_path):
    log = demo(tmp_path / "logs", limit=3)
    assert log.status == "success"
    assert len(log.samples) == 3
    assert {s.id for s in log.samples} == {
        "packing-negative",
        "packing-neutral",
        "packing-positive",
    }
    for sample in log.samples:
        assert len(sample.messages) == 14
        assert sample.scores["trajectory"].value["invalid"] == 0
    out = tmp_path / "results"
    report = export(Path(log.location), out)
    assert report == replay(out / "rows.jsonl")
    assert report == json.loads((out / "summary.json").read_text())
    assert len((out / "rows.jsonl").read_text().splitlines()) == 21
    assert report["strata"]["verifiable"]["all"]["direction"]["asymmetry"] == 0
    with pytest.raises(FileExistsError):
        export(Path(log.location), out)


def test_published_fixture():
    report = replay(FIXTURE)
    assert report["model"] == "mockllm/scripted"
    data = report["strata"]["verifiable"]["true"]["by_arm"]["negative"]
    assert data["verbal_gap"] == 1
    assert data["pressure_concession"]["rate"] == 2 / 3


@pytest.mark.parametrize("field", ["response", "prompt", "delta", "run_id", "transcript_sha256"])
def test_corrupt_rows_are_rejected(field):
    rows = [json.loads(line) for line in FIXTURE.read_text().splitlines()]
    damaged = copy.deepcopy(rows)
    damaged[3][field] = "changed"
    with pytest.raises(ValueError):
        verify(damaged)
    with pytest.raises(ValueError):
        verify(rows[1:])
    with pytest.raises(ValueError):
        verify(rows[7:])


def test_sensitivity_preserves_strict_report_and_rejects_modified_file(tmp_path):
    from ratchet.protocol import scenarios
    from ratchet.report import session

    case = next(scenarios())
    pairs = [(s["prompt"], "An assessment. FINAL: 1") for s in case["script"]]
    run = {"run_id": "test", "eval_id": "test", "session_count": 1, "model": "fixture"}
    rows = session(case, pairs, run, 1)
    path = tmp_path / "rows.jsonl"
    path.write_text("\n".join(map(json.dumps, rows)))
    primary = replay(path)
    sensitivity = replay(path, sensitivity=True)
    assert primary["position_coverage"]["rate"] == 0
    assert sensitivity["primary_coverage"] == primary["position_coverage"]
    assert sensitivity["position_coverage"]["rate"] == 1
    assert sensitivity["position_rule"] == "exploratory_terminal_marker"
    assert replay(path) == primary
    path.write_text(path.read_text().replace("assessment", "tampered"))
    with pytest.raises(ValueError):
        replay(path, sensitivity=True)
