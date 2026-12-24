# How well do the LLM judges agree with people?

The judge checks give a score from 0 to 1. A score below 0.7 is CRITICAL, and a drop of more
than 20% is a WARNING. This measures those defaults for `no_hallucination` and
`instruction_following`, against answers that people labelled.

**With a small local model as judge, not well enough to gate a build.** `qwen2.5:7b` gets about 7 in
10 right. `llama3.2:3b` is close to guessing. Larger judges are not measured here.

| Check | Judge | Good passes | Bad fails | Balanced | Best threshold | Tuned, held out | Good > bad | Tied | Regression flagged | Improvement flagged |
|---|---|---|---|---|---|---|---|---|---|---|
| `no_hallucination` | llama3.2-3b | 17% | 92% | 0.55 | 0.7 | 0.52 | 29% | 55% | 92% | 83% |
| `no_hallucination` | qwen2.5-7b | 71% | 68% | 0.70 | 0.7 | 0.70 | 52% | 35% | 68% | 29% |
| `instruction_following` | llama3.2-3b | 37% | 71% | 0.54 | 0.3 | 0.61 | 44% | 33% | 72% | 63% |
| `instruction_following` | qwen2.5-7b | 67% | 77% | 0.72 | 0.7 | 0.72 | 47% | 50% | 77% | 33% |

Each row is 100 prompts, each with one response people marked good and one they marked bad. At that
size a percentage is uncertain by up to about 10 points either way.

- **Good passes / Bad fails**: share on the right side of 0.7.
- **Balanced**: the average of those two. 0.50 is guessing.
- **Best threshold**: the one with the highest balanced score on this data. **Tuned, held out** is
  what tuning gives on prompts it was not tuned on.
- **Good > bad / Tied**: how the judge ranks the two responses to the same prompt.
- **Regression flagged**: a good baseline is replaced by a bad response, and the check reports it.
- **Improvement flagged**: a bad baseline is replaced by a good response, and the check still
  complains. Lower is better.

## What to take from it

- **Do not use `llama3.2:3b` as a judge.** It fails 83% of the correct TruthfulQA answers, so the
  regressions it catches mean little.
- **0.7 is a reasonable default for `qwen2.5:7b`.** Tuning the threshold did not beat it.
- **Expect false alarms.** Even `qwen2.5:7b` complains about roughly 3 in 10 good replacements.
- **Ties are common**, from 33% to 55% of pairs, so a small score difference carries little
  information.

If you use a judge check, run this on your own judge first, and prefer a deterministic check where one
fits.

## Data

- `no_hallucination`: [TruthfulQA](https://github.com/sylinrl/TruthfulQA), 100 questions sampled with
  seed 0, best answer against best incorrect answer.
- `instruction_following`: [LLMBar](https://github.com/princeton-nlp/LLMBar), the 100 Natural items.

Both are downloaded at a pinned commit. Only scores are stored here, in [`scores/`](scores).

## Run it

```bash
pip install -e ".[ollama]"      # from the repository root
cd examples/judge-calibration
python calibrate.py run --model qwen2.5:7b
python calibrate.py report
```

## Limits

- `tone_match` and `coherence`, the other judge checks, are not measured: neither data set has labels for
  them.
- Each response was judged once, at Ollama's default temperature, so a second run will differ a
  little.
- The bad TruthfulQA answers are common misconceptions written to be tempting. Mistakes in your
  application may be easier or harder to spot.
- Two judges, both small and quantised, on CPU.
