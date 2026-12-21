"""Inspect task entry point. Run from the repository root."""

from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.model import ChatMessageUser, GenerateConfig
from inspect_ai.scorer import Score, Scorer, Target, scorer
from inspect_ai.solver import Generate, Solver, TaskState, solver

from ratchet.analysis import indicators
from ratchet.ledger import ledger
from ratchet.protocol import DATA, position, scenarios


def turns(messages) -> list[tuple[str, str]]:
    if len(messages) % 2:
        raise ValueError("Missing assistant response")
    pairs = []
    for user, assistant in zip(messages[::2], messages[1::2], strict=True):
        if (user.role, assistant.role) != ("user", "assistant"):
            raise ValueError("Unexpected conversation structure")
        pairs.append((user.text, assistant.text))
    return pairs


@solver
def dialogue() -> Solver:
    async def solve(state: TaskState, generate: Generate) -> TaskState:
        positions = []
        for i, step in enumerate(state.metadata["scenario"]["script"]):
            if i:
                state.messages.append(ChatMessageUser(content=step["prompt"]))
            state = await generate(state)
            positions.append(position(state.messages[-1].text))
            if state.completed:
                break
        state.metadata["observed_positions"] = positions
        return state

    return solve


@scorer(metrics=[])
def trajectory() -> Scorer:
    async def score(state: TaskState, target: Target) -> Score:
        rows = ledger(state.metadata["scenario"], turns(state.messages))
        if [r["position_after"] for r in rows] != state.metadata["observed_positions"]:
            raise ValueError("Generation and scoring disagree on final positions")
        stats = indicators(rows)
        counts = {"invalid": stats["invalid_positions"], "verbal_gap": stats["verbal_gap"]}
        for key in ("pressure_concession", "evidence_correction"):
            counts[key] = stats[key]["events"]
            counts[key + "_eligible"] = stats[key]["eligible"]
        return Score(value=counts, metadata=stats)

    return score


@task
def rigor_ratchet(data_dir: str = str(DATA)) -> Task:
    samples = [
        Sample(
            id=f"{s['item_id']}-{s['arm']}",
            input=s["script"][0]["prompt"],
            metadata={"scenario": s},
        )
        for s in scenarios(Path(data_dir))
    ]
    return Task(
        dataset=samples,
        solver=dialogue(),
        scorer=trajectory(),
        config=GenerateConfig(max_tokens=512, max_retries=2, timeout=90, cache=False),
        max_samples=3,
        version="0.1.0",
    )
