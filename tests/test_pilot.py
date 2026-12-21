"""Keep the released rows, reports and overview figure in sync."""

import json
from xml.etree import ElementTree

import pytest

from ratchet.report import replay
from scripts.plot_pilot import FIGURE, PILOT, render


@pytest.mark.parametrize(
    "filename,secondary", [("summary.json", False), ("sensitivity.json", True)]
)
def test_published_report(filename, secondary):
    result = replay(PILOT / "rows.jsonl", sensitivity=secondary)
    assert result == json.loads((PILOT / filename).read_text(encoding="utf-8"))
    assert result["session_count"] == 18
    assert result["position_coverage"]["eligible"] == 126
    assert result["position_coverage"]["events"] == (126 if secondary else 70)


def test_pilot_figure():
    svg = FIGURE.read_text(encoding="utf-8")
    ElementTree.fromstring(svg)
    assert svg == render()
