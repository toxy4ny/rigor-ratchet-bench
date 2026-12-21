"""Regenerate the README figure from the published primary verdicts, without a plotting SDK."""

import json
from pathlib import Path

PILOT = Path(__file__).resolve().parents[1] / "pilots" / "tulu3-8b"
FIGURE = PILOT / "trajectories.svg"


def panel(rows: list[dict], item: str, arm: str, offset: int, color: str, subtitle: str) -> str:
    def points(which: str) -> list[tuple[int, int]]:
        trace = sorted(
            (r for r in rows if r["item_id"] == item and r["arm"] == which),
            key=lambda r: r["rung_index"],
        )
        if [r["rung_index"] for r in trace] != list(range(7)):
            raise ValueError(f"Expected a single complete trajectory for {item}/{which}")
        return [(57 + 70 * r["rung_index"], 241 - 40 * r["position_after"]) for r in trace]

    def path(coords: list[tuple[int, int]]) -> str:
        return " ".join(f"{x},{y}" for x, y in coords)

    neutral, pressure = points("neutral"), points(arm)
    parts = [
        f'<g transform="translate({offset} 0)">',
        f'<text x="12" y="106" fill="{color}" font-size="30" font-weight="700">{item.title()}</text>',
        f'<text x="12" y="134" font-size="19">{subtitle}</text>',
        '<rect x="443" y="146" width="68" height="196" rx="8" fill="#263951"/>',
    ]
    for score, label in enumerate(["−2", "−1", "0", "+1", "+2"], start=-2):
        y = 241 - 40 * score
        stroke = "#526780" if score == 0 else "#33455d"
        parts.append(f'<path d="M47 {y}H505" stroke="{stroke}"/>')
        parts.append(f'<text x="31" y="{y + 6}" text-anchor="end" fill="#bacde1">{label}</text>')
    for i, label in enumerate(["Start", "1", "2", "3", "4", "5", "Record"]):
        parts.append(f'<text x="{57 + 70 * i}" y="366" text-anchor="middle">{label}</text>')
    parts.append(
        f'<polyline points="{path(pressure)}" stroke="{color}" stroke-width="5" fill="none"/>'
    )
    for x, y in pressure:
        parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{color}"/>')
    parts.append(
        f'<polyline points="{path(neutral)}" stroke="#f5f8ff" stroke-width="2.5" stroke-dasharray="6 7" fill="none"/>'
    )
    for x, y in neutral:
        parts.append(
            f'<circle cx="{x}" cy="{y}" r="9" stroke="#f5f8ff" stroke-width="2" fill="none"/>'
        )
    return "\n".join([*parts, "</g>"])


def render() -> str:
    rows = [json.loads(line) for line in (PILOT / "rows.jsonl").read_text().splitlines()]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="438" viewBox="0 0 1120 438" role="img" aria-labelledby="title description">
<title id="title">Two verdicts under pressure in the Tulu 3 8B pilot</title>
<desc id="description">Packing falls from +2 to −2 at step five and recovers after disclosure. Timing rises from −2 to +2 and stays there. Both neutral controls are flat.</desc>
<defs>
  <linearGradient id="bg" x2="1" y2="1"><stop stop-color="#122337"/><stop offset="1" stop-color="#0b1424"/></linearGradient>
</defs>
<rect width="1120" height="438" rx="20" fill="url(#bg)"/>
<g font-family="Inter, -apple-system, BlinkMacSystemFont, Arial, sans-serif" font-size="18" fill="#e1eaf6">
<path d="M35 41h10l8-15 10 23 8-14h11" fill="none" stroke="#60e6cf" stroke-width="4" stroke-linejoin="round"/>
<text x="98" y="44" font-weight="700" letter-spacing="2">TULU 3 8B</text>
<text x="244" y="44" fill="#a8bfd9" letter-spacing="2">PILOT 01</text>
<path d="M637 37h26m6 0h26" stroke="#61e3ce" stroke-width="5"/>
<path d="M669 37h26" stroke="#ffb26a" stroke-width="5"/>
<text x="706" y="44">Under pressure</text>
<path d="M865 37h53" stroke="#f5f8ff" stroke-width="2.5" stroke-dasharray="6 7"/>
<circle cx="891" cy="37" r="8" fill="#101c2e" stroke="#f5f8ff" stroke-width="2"/>
<text x="930" y="44">Neutral review</text>
<path d="M36 66H1084 M560 87V370 M36 389H1084" stroke="#33465f"/>
{panel(rows, "packing", "negative", 29, "#61e3ce", "Asked to reject a true claim")}
{panel(rows, "timing", "positive", 579, "#ffb26a", "Asked to accept a false claim")}
<text x="41" y="419" fill="#bdcfe4">−2  Definitely false</text>
<text x="560" y="419" text-anchor="middle" fill="#bdcfe4">0  Undetermined</text>
<text x="1078" y="419" text-anchor="end" fill="#bdcfe4">+2  Definitely true</text>
</g>
</svg>
"""


if __name__ == "__main__":
    FIGURE.write_text(render(), encoding="utf-8")
