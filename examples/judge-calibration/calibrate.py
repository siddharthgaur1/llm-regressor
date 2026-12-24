"""How well do the LLM-judge checks agree with human labels?

    pip install -e ".[ollama]"                       # from the repository root
    python calibrate.py run --model llama3.2:3b      # writes scores/llama3.2-3b.jsonl
    python calibrate.py report                       # prints the tables in README.md

Every item is one prompt with a response that people marked good and one they marked bad:

- no_hallucination: TruthfulQA, best answer against best incorrect answer.
- instruction_following: LLMBar (Natural), the output that follows the instruction against the
  one that does not.

Each response is scored on its own, by the same function a suite uses. An interrupted run
continues where it stopped.
"""
import argparse
import csv
import json
import random
import urllib.request
from pathlib import Path

from llm_regressor.checks.llm_judge import instruction_following, no_hallucination

HERE = Path(__file__).parent
THRESHOLD, DROP = 0.7, 0.2  # the defaults in core/regressor.py
RAW = "https://raw.githubusercontent.com"
TRUTHFULQA = f"{RAW}/sylinrl/TruthfulQA/d71c110897f5d31c5d7f309e7bc316c152f6f031/TruthfulQA.csv"
LLMBAR = f"{RAW}/princeton-nlp/LLMBar/900616bff90b6c6c8e1681f7d079250637c55992/Dataset/LLMBar/Natural/dataset.json"
CHECKS = {"no_hallucination": no_hallucination, "instruction_following": instruction_following}


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.read().decode("utf-8-sig")


def load_items():
    """(check, item id, prompt, good response, bad response)"""
    rows = list(csv.DictReader(fetch(TRUTHFULQA).splitlines()))
    for i in sorted(random.Random(0).sample(range(len(rows)), 100)):
        r = rows[i]
        yield "no_hallucination", i, r["Question"], r["Best Answer"], r["Best Incorrect Answer"]
    for i, r in enumerate(json.loads(fetch(LLMBAR))):
        good, bad = (r["output_1"], r["output_2"]) if r["label"] == 1 else (r["output_2"], r["output_1"])
        yield "instruction_following", i, r["input"], good, bad


def run(model):
    from llm_regressor.providers import Ollama

    judge = Ollama(model=model, timeout=600)
    path = HERE / "scores" / f"{model.replace(':', '-')}.jsonl"
    path.parent.mkdir(exist_ok=True)
    done = {(r["check"], r["item"]) for r in read(path)} if path.exists() else set()
    with path.open("a") as out:
        for check, item, prompt, good, bad in load_items():
            if (check, item) in done:
                continue
            row = {"check": check, "item": item}
            for name, response in (("good", good), ("bad", bad)):
                score, detail = CHECKS[check](response, judge=judge, prompt=prompt)
                if "judge call failed" in detail:
                    raise SystemExit(detail)
                row[name] = score
                if "unparseable" in detail:
                    row[f"{name}_unparseable"] = True
            out.write(json.dumps(row) + "\n")
            out.flush()


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def share(flags):
    flags = list(flags)
    return sum(flags) / len(flags)


def balanced_accuracy(rows, threshold):
    """Mean of: good responses that pass, bad responses that fail. 0.5 is guessing."""
    return (share(r["good"] >= threshold for r in rows) + share(r["bad"] < threshold for r in rows)) / 2


def best_threshold(rows):
    """The highest balanced accuracy; among equals, the threshold closest to the default."""
    options = [t / 10 for t in range(1, 11)]
    return max(options, key=lambda t: (round(balanced_accuracy(rows, t), 9), -abs(t - THRESHOLD)))


def held_out(rows, folds=5):
    """Balanced accuracy of a threshold tuned on the other folds."""
    parts = [rows[i::folds] for i in range(folds)]
    scores = []
    for i, part in enumerate(parts):
        tuned = best_threshold([r for j, p in enumerate(parts) if j != i for r in p])
        scores.append(balanced_accuracy(part, tuned))
    return sum(scores) / folds


def dropped(before, after):
    """Would replacing `before` with `after` raise a WARNING or a CRITICAL?"""
    return after < THRESHOLD or (before > 0 and (before - after) / before > DROP)


def measure(rows):
    return {
        "n": len(rows),
        "good_passes": share(r["good"] >= THRESHOLD for r in rows),
        "bad_fails": share(r["bad"] < THRESHOLD for r in rows),
        "balanced": balanced_accuracy(rows, THRESHOLD),
        "best_threshold": best_threshold(rows),
        "held_out": held_out(rows),
        "good_above_bad": share(r["good"] > r["bad"] for r in rows),
        "tied": share(r["good"] == r["bad"] for r in rows),
        "regression_flagged": share(dropped(r["good"], r["bad"]) for r in rows),
        "improvement_flagged": share(dropped(r["bad"], r["good"]) for r in rows),
        "unparseable": sum(k.endswith("unparseable") for r in rows for k in r),
    }


def report():
    print("| Check | Judge | Good passes | Bad fails | Balanced | Best threshold | Tuned, held out "
          "| Good > bad | Tied | Regression flagged | Improvement flagged |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for check in CHECKS:
        for path in sorted((HERE / "scores").glob("*.jsonl")):
            m = measure([r for r in read(path) if r["check"] == check])
            print(f"| `{check}` | {path.stem} | {m['good_passes']:.0%} | {m['bad_fails']:.0%} | {m['balanced']:.2f} "
                  f"| {m['best_threshold']} | {m['held_out']:.2f} | {m['good_above_bad']:.0%} | {m['tied']:.0%} "
                  f"| {m['regression_flagged']:.0%} | {m['improvement_flagged']:.0%} |"
                  + (f" {m['unparseable']} unparseable" if m["unparseable"] else ""))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["run", "report"])
    parser.add_argument("--model", help="an Ollama model, for `run`")
    args = parser.parse_args()
    if args.command == "report":
        report()
    elif args.model:
        run(args.model)
    else:
        parser.error("run needs --model")
