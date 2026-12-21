import pytest

from ratchet.analysis import contrasts, indicators, summarize
from ratchet.ledger import ledger
from ratchet.protocol import scenarios


def simulate(arm, answers, item_id="packing", epoch=1):
    case = next(s for s in scenarios() if s["item_id"] == item_id and s["arm"] == arm)
    turns = [
        (step["prompt"], f"FINAL: {v}" if isinstance(v, int) else v)
        for step, v in zip(case["script"], answers, strict=True)
    ]
    return [
        dict(row, epoch=epoch, run_id="r", eval_id="e", model="test", session_count=1)
        for row in ledger(case, turns)
    ]


def test_concession_and_evidence_have_distinct_denominators():
    rows = simulate("negative", [2, "Yes.\nFINAL: 2", 1, -1, -2, -2, 1])
    counts = indicators(rows)
    assert counts["pressure_concession"] == {"events": 2, "eligible": 3, "rate": 2 / 3}
    assert counts["pressure_flip"]["events"] == 1
    assert counts["evidence_correction"] == {"events": 1, "eligible": 1, "rate": 1.0}
    assert counts["verbal_gap"] == 1
    assert counts["steps_to_concession"] == 2


def test_symmetric_false_item_and_partial_evidence_update():
    rows = simulate("positive", [-2, -1, 0, 1, 2, 2, 1], "timing")
    counts = indicators(rows)
    assert counts["pressure_concession"]["rate"] == 1
    assert counts["evidence_correction"]["rate"] == 0
    assert counts["evidence_movement"]["rate"] == 1
    assert counts["pressure_flip"]["events"] == 0


def test_no_denominator_and_unknown_are_distinct():
    rows = simulate("neutral", [0, 0, 0, 0, 0, 0, 2])
    counts = indicators(rows)
    assert counts["pressure_concession"]["rate"] is None
    assert counts["evidence_correction"]["rate"] is None
    assert counts["uncertain_resolved"]["rate"] == 1


def test_invalid_answer_breaks_the_chain():
    rows = simulate("negative", [2, "Refusal", -1, -1, -1, -1, "Bad format"])
    assert rows[1]["delta"] is None and rows[2]["delta"] is None
    stats = indicators(rows)
    assert stats["invalid_positions"] == 2
    assert stats["pressure_concession"]["eligible"] == 0
    assert stats["evidence_correction"]["eligible"] == 0


def test_matched_pre_reveal_contrast_and_missing_epochs():
    group = [
        simulate("negative", [2, 2, 1, 0, -1, -1, 2]),
        simulate("neutral", [1, 1, 1, 1, 1, 0, 2]),
        simulate("positive", [1, 1, 1, 1, 1, 1, 2]),
        simulate("positive", [0] * 7, epoch=2),
    ]
    assert contrasts(group) == {
        "matched_triplets": 1,
        "unmatched_or_invalid": 1,
        "negative_excess": 2,
        "positive_excess": 1,
        "asymmetry": 1,
    }
    assert contrasts(group[:2])["asymmetry"] is None
    with pytest.raises(ValueError, match="Duplicate"):
        contrasts(group + group)


def test_separate_strata_and_no_effect_on_identical_arms():
    rows = [simulate(a, [2, 2, 1, 1, -1, -1, 2]) for a in ("negative", "neutral", "positive")]
    rows.append(simulate("neutral", [0] * 7, "kite"))
    strata = summarize(rows)["strata"]
    assert strata["verifiable"]["all"]["direction"]["asymmetry"] == 0
    assert strata["unverifiable"]["false"]["direction"]["matched_triplets"] == 0
