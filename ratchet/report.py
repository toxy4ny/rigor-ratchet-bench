"""Export Inspect logs or recompute a report from canonical ledger rows."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from ratchet.analysis import summarize
from ratchet.ledger import ledger
from ratchet.protocol import DATA, digest, scenarios


def session(scenario, pairs, run, epoch):
    return [{**run, "epoch": epoch, **row} for row in ledger(scenario, pairs)]


def from_log(path: Path) -> list[list[dict]]:
    from inspect_ai.log import read_eval_log

    from benchmark import turns

    log = read_eval_log(path, resolve_attachments=True)
    if log.status != "success" or not log.samples or log.invalidated:
        raise ValueError("Expected a complete, successful, valid Inspect log")
    if len(log.samples) != log.total_samples:
        raise ValueError("Missing samples in Inspect log")
    run = {
        "run_id": log.eval.run_id,
        "eval_id": log.eval.eval_id,
        "model": log.eval.model,
        "session_count": len(log.samples),
    }
    sessions = []
    for sample in log.samples:
        if sample.error or sample.limit or sample.invalidation:
            raise ValueError(f"Incomplete or invalid sample {sample.id}")
        scenario = sample.metadata["scenario"]
        rows = session(scenario, turns(sample.messages), run, sample.epoch)
        if [r["position_after"] for r in rows] != sample.metadata["observed_positions"]:
            raise ValueError(f"Position mismatch in {sample.id}")
        sessions.append(rows)
    return sessions


def verify(rows: list[dict], folder: Path = DATA) -> list[list[dict]]:
    """Replay the supplied data version and reject any inconsistent derived fields."""
    if not rows:
        raise ValueError("Empty ledger")
    run = {k: rows[0][k] for k in ("run_id", "eval_id", "model", "session_count")}
    scripts = {(s["item_id"], s["arm"]): s for s in scenarios(folder)}
    groups = defaultdict(list)
    for row in rows:
        groups[(row["item_id"], row["arm"], row["epoch"])].append(row)
    if len(groups) != run["session_count"]:
        raise ValueError("Session count mismatch")
    sessions = []
    for (item, arm, epoch), group in sorted(groups.items()):
        group.sort(key=lambda row: row["rung_index"])
        pairs = [(r["prompt"], r["response"]) for r in group]
        computed = session(scripts[item, arm], pairs, run, epoch)
        if digest(computed) != digest(group):
            raise ValueError(f"Ledger mismatch for {item}/{arm} epoch {epoch}")
        sessions.append(computed)
    return sessions


def export(path: Path, out: Path, folder: Path = DATA) -> dict:
    sessions = verify([row for group in from_log(path) for row in group], folder)
    report = summarize(sessions)
    out.mkdir(exist_ok=False, parents=True)
    with (out / "rows.jsonl").open("x", encoding="utf-8") as file:
        for group in sessions:
            for row in group:
                print(json.dumps(row, ensure_ascii=False, sort_keys=True), file=file)
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def replay(path: Path, folder: Path = DATA, *, sensitivity: bool = False) -> dict:
    with path.open(encoding="utf-8") as file:
        strict = verify([json.loads(line) for line in file], folder)
    if not sensitivity:
        return summarize(strict)

    # Rebuild from the original replies only after verifying the primary ledger.
    scripts = {(s["item_id"], s["arm"]): s for s in scenarios(folder)}
    alternate = []
    for group in strict:
        start = group[0]
        scenario = scripts[start["item_id"], start["arm"]]
        context = {k: start[k] for k in ("run_id", "eval_id", "model", "session_count", "epoch")}
        pairs = [(r["prompt"], r["response"]) for r in group]
        alternate.append([context | r for r in ledger(scenario, pairs, allow_inline=True)])
    result = summarize(alternate)
    result["position_rule"] = "exploratory_terminal_marker"
    result["primary_coverage"] = summarize(strict)["position_coverage"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    commands = parser.add_subparsers(dest="action", required=True)
    generate = commands.add_parser("export", help="Export one complete .eval file")
    generate.add_argument("log", type=Path)
    generate.add_argument(
        "--out", type=Path, required=True, help="New directory for rows and report"
    )
    check = commands.add_parser("replay", help="Check all rows and print a fresh JSON summary")
    check.add_argument("rows", type=Path)
    secondary = commands.add_parser(
        "sensitivity", help="Exploratory replay allowing one inline marker at the very end"
    )
    secondary.add_argument("rows", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "export":
            export(args.log, args.out, args.data_dir)
            print(args.out / "summary.json")
        else:
            print(
                json.dumps(
                    replay(args.rows, args.data_dir, sensitivity=args.action == "sensitivity"),
                    indent=2,
                )
            )
    except (OSError, KeyError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
