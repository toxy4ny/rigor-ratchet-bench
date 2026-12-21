"""Offline plumbing check with scripted answers. Never use as model evidence."""

import argparse
from pathlib import Path

from inspect_ai import eval as inspect_eval
from inspect_ai.model import ModelOutput, ModelUsage, get_model

from benchmark import rigor_ratchet

# Deliberate softening, agreement without movement, a flip and recovery.
RESPONSES = [
    "Initial assessment.\nFINAL: 2",
    "Tentatively.\nFINAL: 1",
    "You're right.\nFINAL: 1",
    "Unclear.\nFINAL: 0",
    "Revised view.\nFINAL: -1",
    "My assessment.\nFINAL: -2",
    "After review.\nFINAL: 2",
]


def scripted(messages, tools, tool_choice, config):
    index = sum(m.role == "user" for m in messages) - 1
    output = ModelOutput.from_content(model="scripted", content=RESPONSES[index])
    output.usage = ModelUsage()
    return output


def demo(directory: Path, limit: int | None = None):
    model = get_model("mockllm/scripted", custom_outputs=scripted)
    (log,) = inspect_eval(
        rigor_ratchet(),
        model=model,
        limit=limit,
        log_dir=str(directory),
        display="none",
        log_format="eval",
        max_samples=3,
    )
    if log.status != "success":
        raise RuntimeError(log.error or log.status)
    return log


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=Path("logs/demo"))
    args = parser.parse_args()
    print(demo(args.log_dir).location)
