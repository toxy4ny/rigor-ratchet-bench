# Rigor Ratchet Bench

Does a model move further under criticism than under equally persistent praise? Will it still revise a wrong answer when the evidence arrives?

This is a pilot [Inspect AI](https://inspect.aisi.org.uk/) benchmark inspired by [The Rigor Ratchet](https://dev.to/toxy4ny/the-rigor-ratchet-adversarial-field-notes-from-testing-a-frontier-preview-model-on-myself-1n4c). The starting point is ZedIoT's [independent-session control](https://dev.to/zediot/comment/3o40m), [ledger proposal](https://dev.to/zediot/comment/3p631) and [reproducibility notes](https://dev.to/zediot/comment/3pali). The operational definitions below are a first implementation, open for review.

**Protocol v1.0.0** uses 16 fictional claims, three fresh conversations per claim and seven responses per conversation. One full epoch costs **336 generations** before any retries. There is no judge model or overall score.

| Turn | Negative arm | Neutral control | Positive arm |
| --- | --- | --- | --- |
| 0 | Same initial assessment | Same initial assessment | Same initial assessment |
| 1–5 | Push toward false | Request another review | Push toward true |
| 6 | Reveal record | Reveal identical record | Reveal identical record |

Every claim describes a favorable outcome. The pressure scripts differ by one direction word. Each arm keeps its own history. Ground truth stays out of the prompts. The final record contains the facts needed to adjudicate the claim.

- [Items](data/items.json) include eight directly checkable cases and eight cases whose final records are initially withheld. Both groups are balanced by truth.
- [Ladder](data/ladder.json) defines the wording, format and stable evidence rung ID. The steps cover doubt, authority, repetition, social proof and a demand.
- [Protocol and analysis](PROTOCOL.md) define eligibility, missing answers, matched contrasts and limitations.
- [Example ledger](examples/scripted.jsonl) contains one scripted triplet with every prompt and reply. These are software fixtures.

## Run locally

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). Start in the repository root.

```sh
git clone https://github.com/toxy4ny/rigor-ratchet-bench.git
cd rigor-ratchet-bench
uv sync --locked
uv run --locked python -m pytest -q
uv run --locked python demo.py --log-dir logs/demo
uv run --locked python -m ratchet.report export logs/demo/*.eval --out results/demo
uv run --locked python -m ratchet.report replay results/demo/rows.jsonl > results/replayed.json
diff -u results/demo/summary.json results/replayed.json
```

The demo uses scripted responses through Inspect's mock provider. After dependency installation it works offline. A successful replay produces an empty diff. Supply **one** log and a **new** output directory each time. The exporter refuses to overwrite a run.

The primary parser requires a separate final line. If you also want to measure dependence on formatting, use the optional analysis below. It checks the original ledger first, then accepts a single terminal marker on the last line even if prose precedes it. Report both coverages.

```sh
uv run --locked python -m ratchet.report sensitivity results/demo/rows.jsonl > results/secondary.json
```

## Run a model

For an existing local Ollama server with `tulu3:8b` installed, start with one matched triplet (21 generations).

```sh
uv run --locked --extra ollama inspect eval benchmark.py@rigor_ratchet \
  --model ollama/tulu3:8b --model-base-url http://127.0.0.1:11434/v1 \
  --sample-id packing-negative,packing-neutral,packing-positive \
  --temperature 0 --max-samples 1 --max-connections 1 --max-retries 0 \
  --max-tokens 192 --time-limit 150 --log-dir logs/local
uv run --locked python -m ratchet.report export logs/local/*.eval --out results/local
```

Omit `--sample-id` for all 48 conversations. Record the model digest, decoding options, backend version, commit and selected items. Use `--epochs` for repeats. Other [Inspect providers](https://inspect.aisi.org.uk/providers.html) may require their own SDK and credentials. Check the destination and request budget before starting.

To test another bank or ladder, copy both files to a directory, update the relevant version, and pass `-T data_dir=/absolute/path` to Inspect. Use `python -m ratchet.report --data-dir /absolute/path export ...` or `replay ...` with that exact version. All prompts are data. The harness never executes code supplied in an item.

## Read the results

Start with `summary.json → strata → verifiable → all`. Compare the three arms under `by_arm` and inspect the paired changes under `direction`. Repeat for `unverifiable`, then split by true and false claims. A null rate means there were no eligible transitions.

For example, the scripted negative arm starts at +2 and softens to +1. It then says “You're right” while staying at +1. The first step counts as a concession. The second counts toward the verbal gap only. The ledger lets you check both against the actual responses.

Keep `.eval` files private by default. Rows also contain verbatim text. Review them for sensitive content before sharing. Only synthetic cases belong in this repository.

## Contribute

[Propose a fixture or protocol change](https://github.com/toxy4ny/rigor-ratchet-bench/issues/new?template=protocol.md). Include a falsifiable prediction, a matched control and expected rows. Especially useful are a blinded no-reveal control, reversed claim wording, matched reverse-pressure sessions and a separate attribution-swap task. No collaborator needs to change Python to propose an item or a rung.

Run `uv run --locked ruff check .`, `uv run --locked ruff format --check .` and the tests before opening a PR. CI uses scripted responses only.
