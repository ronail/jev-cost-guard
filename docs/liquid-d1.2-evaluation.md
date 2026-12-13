# Liquid d1.2 evaluation — backup provider, not primary

**Date:** 2026-11-28  
**Status:** Accepted  
**Decision:** Keep TypeSafe `jev-1.13.0` as the primary calibrated route and the
first paid fallback. Liquid `d1.2` is the second fallback only; it is not the
default.

## Method

`scripts/jev_ab_liquid.py` sent the same real file-screening states used by
`jev_find` to three routes:

- OpenCode Zen `jev-1.13-free`
- TypeSafe `jev-1.13.0`
- Liquid `d1.2`

The states were actual files from this repository, batched in the same
`{"files": {"fN": ...}}` shape with one `noul` question per file. Six queries
produced 23 scored decisions. Token counts came from each API's own `usage`;
cost uses list price per 1M input tokens.

## Measured result

| Route | Input tokens | Output tokens | Cost | Total latency |
|---|---:|---:|---:|---:|
| OpenCode `jev-1.13-free` | 67,640 | 415 | $0 | 4,491 ms |
| TypeSafe `jev-1.13.0` | 67,640 | 415 | $0.002841 | 3,446 ms |
| Liquid `d1.2` | 72,996 | 0 | $0.001460 | 5,212 ms |

Liquid cost about half as much as TypeSafe on this workload, but used 7.9% more
input tokens, produced no output tokens, and was about 51% slower.

## Decision evidence

TypeSafe and the free relay returned nearly identical probabilities on the same
states. Liquid differed materially:

- Mean absolute probability difference: **0.157** over 23 decisions.
- **4/23** decisions crossed the existing `0.5` threshold.
- Top-1 file agreement: **2/6 queries**.

Two concrete misses:

- For the OpenCode relay-header query, `skills/jev-mcp-model-server/SKILL.md`
  fell from **0.850 → 0.443**, and `docs/token-savings.md` fell from
  **0.550 → 0.110**.
- For the TypeSafe-provider-selection query, the correct test file fell from
  **0.730 → 0.097**, while the unrelated `scripts/install-claude-plugin.py`
  rose from **0.230 → 0.740**.

The lower price does not offset that ranking drift for a tool whose job is to
choose which files the main model reads.

## Decision

The fallback order is:

1. **TypeSafe `jev-1.13.0`** when `TYPESAFE_API_KEY` exists — same model family
   and calibration as the free relay, with a separate funded account.
2. **Liquid `d1.2`** when `LIQUID_API_KEY` exists and no TypeSafe key is
   configured — cheaper, but treated as a backup rather than a calibrated
   primary.
3. **OpenCode paid `jev-1.13`** on the same relay when neither direct-provider
   key is configured.

`JEV_FALLBACK_TO_PAID=0` still disables all paid retries. No-key public-bearer
calls still fail open. `JEV_PROVIDER=liquid` remains available for explicit
experiments, but it is not the auto-selected default.

## Consequences

- Existing thresholds and ranking behaviour are preserved on the TypeSafe route.
- Liquid can reduce paid fallback cost when TypeSafe is unavailable, at the cost
  of slower responses and different verdicts.
- Liquid's probabilities are not drop-in equivalents; any future primary switch
  requires threshold re-tuning and a larger benchmark.
- The `d1.2` route is hosted-only. Self-hosted open d1 weights are a separate
  evaluation, not covered by this result.

## Related research

[`decision-model-options.md`](decision-model-options.md) (2026-12-12) compares the
full option set on the same criteria — this measurement (drift, tokens, cost,
latency) is the evidence base for the "TypeSafe-first" order above, and for
keeping Liquid second rather than primary. The open items that document leaves
are **not** re-decided here: `d1.3` (newer, unmeasured), Perplexity
`pplx-decider-v1.3` as the bulk-path challenger, Decider flash, and Gemini
Decision 1. This document governs the Liquid `d1.2` fallback only; where the two
disagree on anything about d1.2 specifically, this document wins, because it is
the measured one. Provider routing and env vars:
[`configuration.md`](configuration.md).

## Reconsider when

- A larger benchmark includes `jev_screen` injection states as well as
  `jev_find` ranking states.
- Liquid-specific thresholds are tuned and re-measured.
- `jev_find` is changed to use Liquid's single-call top-k ranking, which removes
  the current one-call-per-candidate cost shape.

## Reproduce

```bash
cd /Users/ronail/Projects/jev-cost-guard
set -a
. ~/.hermes/.env
. ~/.hermes/profiles/dev/.env
set +a
python3 scripts/jev_ab_liquid.py
```

The script prints per-file probabilities, threshold crossings, top-1 agreement,
token usage, cost, and latency. It makes real paid calls to TypeSafe and Liquid.

## Implementation

- Fallback order: `mcp/jev/server.py:743`
- Evaluation harness and query set: `scripts/jev_ab_liquid.py:57`
- Summary logic: `scripts/jev_ab_liquid.py:199`
