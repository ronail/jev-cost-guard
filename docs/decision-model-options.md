# Decision-model options for jev-cost-guard — research & decision (2026-12-12)

Status: decided, pending A/B. Primary stays `jev-1.13-free` (Zen relay);
funded order is TypeSafe `jev-1.13.0` → Liquid. Strongest challenger is
Perplexity `pplx-decider-v1.3` for the bulk path only. See Verdict and
Head-to-head below. P0 doc-truth fix is done (`env.example`, SKILL.md).

Scope: which System One *decision* model/provider should answer `jev_health`,
`jev_summarize`, `jev_find` and the two gate hooks. Local baseline is the code in
`mcp/jev/server.py` + `hooks/lib/gates.py`; external candidates were checked at the
vendor on 2026-12-12.

## Verdict (final, 2026-12-12)

**Primary stays `jev-1.13-free` (Zen relay). Funded order: TypeSafe direct
`jev-1.13.0` first, Liquid second. Gates stay on jev. The only sanctioned
challenger is Perplexity `pplx-decider-v1.3`, bulk path (`jev_find`) only,
pending the A/B. Do not promote Liquid `d1.3` or Decider flash on price, and do
not flip any pin on release day.**

Per-path summary (evidence in Head-to-head): gates → jev-1.13.0 (thresholds are
tuned on jev, fastest per-call, zero integration); bulk ranking → Decider v1.3
on paper (published 70 vs 66/58, half the price, 256k headroom), pending the
same pre-registered criteria as every other challenger.

Three reasons, in priority order:

1. **Calibration is the only thing this project consumes, and only jev's is
   validated here.** `jev_find` ranks by `noul` and `hooks/lib/gates.py` gates at
   0.70 / 0.50 / 0.70 — thresholds explicitly seeded from published jev
   implementations. The single recorded verdict in
   `~/.hermes/profiles/dev/logs/jev-verify.jsonl` is `model=jev-1.13.0`. Swapping
   the model under a 0.50 `destructive` gate is a behaviour change, not a price
   change; cost is not a reason to take it.
2. **The free tier is the same canonical model, so it strictly dominates paid
   jev on cost.** The Zen catalog lists `jev-1.13-free` and `jev-1.13` with the
   same `canonical_id: typesafe/jev-1.13.0`, `price.input 0.042` vs `0`, and
   `limit.context 64000`. Paying $0.042 for the same weights buys reliability,
   not quality.
3. **Model price only matters on the bulk path, and there it is a real
   percentage.** `jev_find` sends up to `_FIND_BATCH_CHARS = 40000` chars
   (≈10k tokens) of file bodies per request, i.e. the decision model re-reads
   nearly the same bytes it is meant to save. At $0.042/M against a $0.15/M main
   model that is a **28 % overhead** on every screened batch; at $0.02/M it is
   13 %; at a $3/M main model it drops to 1.4 %. So the free tier earns its
   place on `jev_find` specifically, and the paid route is noise for
   `jev_summarize`/verdict (≈1,100-token calls → $0.00004 each, $0.04 per 1,000).

If you want exactly one route and no relay games: **TypeSafe direct
`jev-1.13.0`**. 40 kB of state costs $0.00042, the calibration matches the shipped
thresholds, and it removes the UA-fingerprint and public-bearer machinery from the
critical path.

## The option set, measured at the vendor

| # | Route | Model ids | Price /1M input | Context | Status at 2026-12-12 |
|---|---|---|---|---|---|
| A | OpenCode Zen relay (free) | `jev-1.13-free` | $0 | 64,000 (Zen catalog) | live; listed under "free models"; **"not a promise of unlimited or permanent free inference"**, "for a limited time" |
| B | OpenCode Zen (paid) | `jev-1.13`, `jev-1.14` | $0.042 | 64,000 | live, billable |
| C | TypeSafe direct | `jev-1.13.0` (repo default), `jev-1.14.0` | $0.042 | 32,000 (Vercel/Pydantic registry) | live; early access |
| D | Liquid direct | `d1.2`, `d1.3`, `d1.2-ultra`, `d1.3-ultra` | $0.02 / $0.02 / $0.042 / $0.042 | 65,536 per question incl. state; 250,000 B text per question | live; `d1.3` went live **2026-12-11**; `d1`/`d1.1` deprecated |
| E | Vercel AI Gateway | `typesafe-ai/jev` | $0.04 | 32,000 | live; same model, extra hop |
| F | OpenRouter Decisions (alpha) | `typesafe/jev-1.13` | $0.042 | — | approval-gated; model not publicly listed |
| G | Command Code "free deal" | jev via `api.commandcode.ai` | $0 | — | third-party promo, unvetted |
| H | No model (lexical/jgrep only) | — | $0 | — | already stage 1 of `jev_find` |
| I | Other decision models on the same Console endpoint | `gemini-decision-1`, `gpt-6-luna-decision` | $0.10 (Luna $0.20 above 272k) | 262k | same System One request as jev; **below-median accuracy, 2.4× jev's price** — see the Gemini section |
| J | Perplexity Decisions API | `pplx-decider-v1.3` (27B), `pplx-decider-flash-v1.3` (4B, open weights) | $0.02 / **$0.01** | 256k (AA: 262k), 8 images/question | **wire-compatible with System One**; 27B is above-median, 4B is below it; free routes exist (OpenRouter `:free`, local Mac) — see the Decider section |

All of A–E **and J** speak the **same request/answer shape**
(`{"model","state","questions"}` → `answers[<q>].noul`, plus
`usage.{input_tokens,output_tokens}`), which the repo already exploits. That is
the single most important fact in this document: for every serious contender the
switching cost is a config value plus, at worst, one provider branch — so no
option can be defended on "migration cost" grounds and none needs a fork.

## Have vs missing in this repo

**Have (verified in code)**

- Four routes behind one transport: Zen free/paid, TypeSafe direct, Liquid direct
  (`_resolve_jev_target`, `_systemone_post`, `mcp/jev/server.py:441-800`).
- Ordered paid fallback on 429/403 with a real Zen key: TypeSafe → Liquid →
  Zen paid; `JEV_FALLBACK_TO_PAID=0` fails open; no-key never falls back
  (`server.py:735-785`, pinned by `tests/test_liquid_fallback.py`).
- Pinned model ids on purpose, so thresholds stay meaningful (`_DEFAULT_TYPESAFE_MODEL`,
  `_DEFAULT_LIQUID_MODEL`, with the rationale in comments).
- `jev_find` ranks rather than gates (`threshold` is an optional filter, banding is
  informational), which is the drift-tolerant shape — and `hooks/lib/gates.py`
  is the drift-*intolerant* shape (0.70 / 0.50 / 0.70). The repo already has both
  tiers of consumer but one provider choice for both.
- Protocol/response handling, key precedence (`~/.hermes/.env` → profile `.env`),
  zero pip dependencies.

**Missing**

- **Measured comparison exists for Liquid d1.2 only — see
  [`liquid-d1.2-evaluation.md`](liquid-d1.2-evaluation.md) (2026-11-28, Accepted).**
  The harness is `scripts/jev_ab_liquid.py` (real repo states, the exact batched
  `{"files":…}` body `jev_find` sends, per-file probabilities, Δprob,
  0.5-crossings, top-1 agreement). 23 scored decisions: Liquid mean |Δprob| vs
  jev **0.157**, **4/23** crossed the 0.5 threshold, top-1 agreement **2/6**
  queries; Liquid cost ~half of TypeSafe but used 7.9 % more input tokens and
  was ~51 % slower. That is the evidence behind the TypeSafe-first fallback
  order. **It also corrects an earlier line in this document:** the harness has
  produced numbers (§23), and tokens were taken from each API's own `usage`.
  What remains missing is everything the 23-decision run cannot support: its
  `PRICE` map lacks `d1.3`, `d1.3-ultra` and `jev-1.14`, it hardcodes 6 queries
  (≈43 decisions available, 23 scored) — below a promotion sample — and there is
  no cached raw output or analytics-ledger evidence (`~/.hermes/profiles/dev/logs/
  jev-mcp-calls.jsonl`: 0 rows; `jev-verify.jsonl`: 1 row).
- **No per-path provider policy.** The gate path and the bulk-ranking path have
  opposite tolerances for calibration drift, yet `JEV_PROVIDER` is global.
- **Silent auto-promotion — FIXED 2026-12-12.** `_resolve_jev_target` selects
  TypeSafe whenever `TYPESAFE_API_KEY` exists. `mcp/jev/env.example` and
  `jev-mcp-model-server` now state this rule and the `JEV_PROVIDER=opencode`
  override at the point where the default is described.
- **No latency/uptime telemetry per provider.** One local observation:
  8,440-char verdict, `noul=0.89`, `jev-1.13.0`, **874 ms**. TypeSafe publishes
  70–500 ms; the single local call is outside that range (n=1, not a
  contradiction, just unmeasured).
- **Free-tier expiry has no tripwire.** Zen documents the free offer as limited
  time; nothing in the repo notices when the free model disappears other than the
  429/403 → paid fallback path.

## Why each alternative loses

| Option | Why not the default |
|---|---|
| Liquid `d1.2` primary | Same price as `d1.3` but now the *previous* model; **measured** ranking drift against thresholds tuned on jev (23 decisions: mean \|Δprob\| 0.157, 4/23 crossed 0.5, top-1 2/6 — see [`liquid-d1.2-evaluation.md`](liquid-d1.2-evaluation.md)); the only cost advantage ($0.02 vs $0.042) is $0.20 vs $0.42 per 1,000 full 40 kB batches. |
| Liquid `d1.3` primary, today | Shipped 2026-12-11 — no measurement exists for it here, and it is the cheaper-but-newer sibling of `d1.3-ultra` ($0.042, Decision Index v2.1 76.4, 191 ms in the vendor's own benchmark). Adopt after the A/B, not on release day. Its 65,536-token/question budget is a real advantage for `jev_find`, but only if the ranking holds. |
| Liquid `d1.3-ultra` | Same $0.042 as jev plus extra question types (`choice` with `order`, `boxes`, audio timestamps) this project never asks for. The docs disagree on which of those `d1.3` already has (one page assigns ranked choices to both `d1.3` and `d1.3-ultra`, the Decisions guide reserves `order` for `d1.3-ultra`) — resolve that before designing around it. |
| Vercel AI Gateway (E) | Same model, 5 % cheaper than direct, one more account and hop. Not worth a fourth credential at this volume. |
| OpenRouter Decisions alpha (F) | Approval-gated and the model is not publicly listed; a dependency you cannot onboard on demand is not an option. |
| Command Code free (G) | Third-party promo route for someone else's product; introduces a vendor, a ToS and a data-path question to save $0.42 per 1,000 batches. |
| `gemini-decision-1` | Below-median accuracy (AA index 66 vs median 68), 2.4× jev's price, no free route on the Zen catalog, no automatic fallback because it is not a `-free` id. See the dedicated section below. |
| `gpt-6-luna-decision` | Artificial Analysis puts GPT-6 Luna (Low) at 55 — under jev's 58 on the same board — for $131 vs $42 per 1M tasks. Same shape, worse deal. |
| No model at all (H) | `jev_find`'s stage 1 is already free lexical/jgrep; dropping stage 2 loses semantic ranking for the exact calls the tool exists for. Keep H as the offline fallback it already is. |

## Gemini Decision 1 — investigated 2026-12-12, rejected as the default

Available three ways: Google's own `POST /v1beta/decisions` (body field is `input`,
not `state`), OpenRouter's System One route (`google/gemini-decision-1`), and
OpenCode **Console** at `https://opencode.ai/inference/systemone/v1/systemone` —
the last one takes "the same System One request as Jev, on the same endpoint".

| Property | Value | Does it help this project? |
|---|---|---|
| Price | $0.10 / 1M input, output free | **No — 2.4× jev, 5× Liquid d1.3** |
| Context | 262,144 tokens, 0 output | Not today (batches ≈10k); yes for whole-repo screening |
| Questions per request | 1–1,000 | Not today (`jev_find` sends 8–12) |
| Inputs | text, image, audio, video, PDF | **Yes, uniquely** — jev takes text + PNG/JPEG only |
| `noul` range | clamped 0.01–0.99 | Harmless: the gates live at 0.50/0.70, not 0.99 |
| Latency | 150–250 ms vendor (≤16k ctx); AA measures 211 ms | Comparable to jev (70–500 ms claimed, 874 ms observed once) |
| AA Decision Index | **66** — below median (68) out of 28 models | **No** — the axis that matters most here |
| AA cost per 1M tasks | **$345** vs median $137 | **No** |
| Free tier | AI Studio: 200 req/min, 50k tok/min, 10k req/day | Native adapter only, and 50k tok/min ≈ **5 `jev_find` batches per minute** |

The comparison that decides it: on Artificial Analysis' board Gemini Decision 1
scores **66 against a median of 68** — below average — while costing **$345 per 1M
tasks against jev's $42** (Jev 1.13: index 58 on the v1.0, 11-model board, $42,
127 ms). The 58 was a different board revision, so treat *rank within a board* as
the signal, not a 58-vs-66 subtraction. Paying 8× per resolved task for
below-median accuracy is the wrong direction for a module whose entire output is a
probability that gets thresholded.

Cost at this project's ticket, $0.10/M:

| Unit | Gemini Decision 1 | jev $0.042 | Liquid d1.3 $0.02 |
|---|---|---|---|
| verdict / summarize (≈1.1k tok) | $0.00011 | $0.000046 | $0.000022 |
| 1,000 verdicts | $0.11 | $0.046 | $0.022 |
| one 40 kB `jev_find` batch (≈10k tok) | $0.0010 | $0.00042 | $0.00020 |
| overhead vs a $0.15/M main model reading the same bytes | **67 %** | 28 % | 13 % |

That last row is the killer: at $0.10/M the decision model re-reads the state at
two-thirds of the main model's own price, so `jev_find` keeps only a third of the
tokens it currently saves.

Two engineering facts for anyone trying it anyway:

- **It drops in without a code change, via Console**: `JEV_PROVIDER=opencode`,
  `JEV_ENDPOINT=https://opencode.ai/inference/systemone/v1/systemone`,
  `JEV_MODEL=gemini-decision-1`. `_resolve_jev_target` honours `JEV_ENDPOINT` on
  the relay branch and `_systemone_post` sends the same
  `{"model","state","questions"}` body.
- **But the fallback silently disappears**: the paid-retry branch in
  `_systemone_post` is gated on `default_model.endswith("-free")`, so a 429 on
  `gemini-decision-1` raises instead of falling back. It also never appears in the
  Zen free catalog (Console ≠ Zen billing), so there is no $0 version at all.

**Where it would be the right call:** the day this module has to decide over a
PDF, an audio clip, a screen recording or a screenshot — `jev_summarize` over a
rendered UI, or a gate that reads an image — Gemini Decision 1 is the only route
here that accepts those in `state`, with 262k of room. That is a feature question,
not a price question, and it isn't being asked yet.

**Also surfaced:** Perplexity's Decisions API — full comparison in the next
section. **Correction to an earlier line in this document:** I first wrote that
Decider's request shape is not System One and would need an adapter. That was
wrong; it is the same shape.

## Perplexity Decider v1.3 — compared 2026-12-12, wire-compatible

`POST https://api.perplexity.ai/v1/decisions`, `Authorization: Bearer
<PERPLEXITY_API_KEY>`, body `{"model","state","questions"}` — **the same body
`_systemone_post` already builds**, with the same question types (`noul`,
`choice`, `score`), the same `criteria: {"true": …, "false": …}` shape, and the
same response envelope (`{"model","answers":{<q>:{"type","noul"}},"usage":
{"input_tokens","output_tokens"}}`). `locate` is extra (v1.3 only: verbatim spans
with offsets).

| Property | Decider v1.3 | Decider flash v1.3 | vs jev 1.13 |
|---|---|---|---|
| Model | `pplx-decider-v1.3` (27B) | `pplx-decider-flash-v1.3` (4B) | 1.13.0 |
| Price /1M input | **$0.02** | **$0.01** | $0.042 |
| Output / per-request fee | free / none | free / none | free / none |
| Context | 256,000 | 256,000 | 32k direct, 64k relay |
| Questions/request | ≥ 1 (≤ 100 with grounding) | same | 8–12 in `jev_find` |
| Images | 8/question, base64 PNG/JPEG/WebP | same | PNG/JPEG (relay) |
| AA Decision Index | **70**, #10/28, median 67 | — | 57.5–58 on the 23/11-model snapshots |
| AA cost per 1M tasks | **$68** (median $137) | lower | $42 |
| Latency | 289 ms (AA) | — | 127 ms (AA), 874 ms observed once |

The AA caveat still applies: jev's numbers come from earlier, smaller board
revisions, so "70 > 58" is an extrapolation, not a same-board measurement. Within
any single snapshot the signal is consistent — Decider sits **above** the median,
Gemini Decision 1 **below** it.

Cost at this project's ticket:

| Unit | Decider v1.3 | Decider flash | jev | Liquid d1.3 |
|---|---|---|---|---|
| verdict (≈1.1k tok) | $0.000022 | $0.000011 | $0.000046 | $0.000022 |
| one 40 kB `jev_find` batch (≈10k tok) | $0.00020 | $0.00010 | $0.00042 | $0.00020 |
| overhead vs a $0.15/M main model | 13 % | **6.7 %** | 28 % | 13 % |

What it would actually cost to support, measured against this code:

- `_provider_for` (`server.py:238`) returns `"opencode"` for any endpoint that is
  not `typesafe.ai` / `liquid.ai`, so a bare `JEV_ENDPOINT` pointing at Perplexity
  would be misclassified and would look for an **OpenCode** key — a confusing 401,
  not a working route. Real support is ~30 lines: a `perplexity` provider name, a
  `PERPLEXITY_API_KEY` lookup, a `_resolve_jev_target` branch, and a plain
  `Bearer` header (no OpenCode fingerprint).
- Everything downstream already fits: `_usage_add` reads `input_tokens` /
  `output_tokens`, `jev_find` reads `answers[q]["noul"]`, the `noul`-requires-
  instructions rule is satisfied because the repo always sends `instructions`.
- The paid-retry branch is safe by accident: it only fires for `*-free` ids, so a
  Decider 429 raises instead of silently swapping models mid-gate — which is the
  behaviour you want.

Two operational rules if this ever ships:

1. **Pin the versioned id, never `-latest`.** Perplexity's alias "can move to a
   newer decision model over time"; the repo's whole threshold story assumes a
   fixed model, and Perplexity's own docs say to name the version when thresholds
   matter.
2. **Leave margin in the thresholds.** Their docs state identical requests can
   differ in the second decimal place — a 0.50 gate with no band is a coin flip
   under jitter. (The existing gates at 0.50/0.70 are coarse enough; don't tighten
   them.)

**Verdict:** not the primary today — it is a third vendor for a module whose only
measured behaviour is jev's. But it is now the **strongest challenger**, ahead of
Liquid, because it costs the same $0.02 while sitting above the median on the only
cross-vendor decision benchmark, and it needs a provider branch rather than an
adapter. Add it as the third arm of the A/B (`jev-1.13.0` vs `d1.3` vs
`pplx-decider-v1.3`) and decide on the same pre-registered criteria. Its flash 4B
at $0.01 is the interesting one for the bulk path — but cheap is not the same as
better; see the flash subsection below.

Two side findings worth keeping: Perplexity returns `x-ratelimit-limit/remaining/
used/reset` on every response — the per-provider telemetry this repo is missing —
and **Decider for Mac** serves `pplx-decider-flash-v1.2` locally at
`127.0.0.1:8080/v1/decisions` for $0, which is a genuinely free (if older, 4B)
route with no network dependency.

### Decider flash v1.3 — the 4B sibling, considered separately

`pplx-decider-flash-v1.3`: same endpoint, same body, **$0.01/M input**, 262k context,
text + image, output free — and open weights (Apache 2.0, Qwen3.5-4B, distilled
from the 27B). Numbers, all from the same board as everything else here:

| | flash v1.3 | v1.3 (27B) | jev 1.13 | Gemini Dec 1 |
|---|---|---|---|---|
| Price /1M | **$0.01** | $0.02 | $0.042 | $0.10 |
| AA Decision Index | **64** — #19/28, median 67 | 70 — #10/28 | 57.5–58 (older boards) | 66 — below median |
| AA cost per 1M tasks | **$34** — #2/28 | $68 | $42 | $345 |
| AA latency | **178 ms** — #13/28 | 289 ms | 127 ms | 211 ms |
| Jev Decision Index (37 public evals) | 55.1 — knowledge **38.9**, retrieval 66.4, tools 77.1 | higher | — | — |
| Pydantic AI decision suite | **69.3 %** — #16/19, registry median 80.3 % | — | — | — |
| Overhead on a 40 kB batch vs $0.15/M main | **6.7 %** | 13 % | 28 % | 67 % |

Perplexity's own positioning is unusually honest: it is "for high-volume decisions
with clear criteria, such as routing, labeling, filtering, or simple extraction,
where half the input price matters", and it is *ahead of jev 1.14 on multilingual
tests but behind it in finance, programming and law*.

**Verdict for this project: flash is the right model for a different job, and the
one job it might fit is `jev_find` — not the gate path.**

- **Gate path: no.** `hooks/lib/gates.py` decides *allow / ask / deny* on a
  destructive-command `noul` at 0.50 against thresholds seeded from published jev
  implementations. A below-median model with a knowledge axis at 38.9 is the wrong
  thing to put under a deny decision to save $0.03 per 1,000 verdicts.
- **`jev_find`: arguable, and worth measuring.** Its two best axes are retrieval
  (66.4) and tools (77.1), which is closer to "does this file help answer the
  query" than anything else in the board; its worst axis (knowledge) is not the
  workload.
- **But the saving is small enough to be erased by one bad ranking.** Flash saves
  $0.00032 per 40 kB batch against jev. One extra 4 KB file read by the main model
  — the direct consequence of ranking one pick worse — costs ≈$0.00015. Two extra
  reads and the entire saving is gone. `jev_find`'s value is *which files the agent
  then reads*, so a 4B model must hold top-1 agreement, not merely look cheap.
- **Never promote on price alone.** Put it in the A/B as a fourth arm at most, and
  read the result as "does flash keep jev's ordering on this repo's files", not
  "is it cheaper".

Two new facts that matter more than the price:

1. **There is a free flash route.** `perplexity/pplx-decider-flash-v1.3:free` exists
   on OpenRouter, and **Decider for Mac** serves `pplx-decider-flash-v1.2` locally at
   `127.0.0.1:8080/v1/decisions` — $0, no quota, no network, same contract. Free
   routes now rank: **Zen `jev-1.13-free`** (same canonical model as paid jev, no
   quality delta) > OpenRouter flash `:free` / local Mac flash v1.2 (free, but a
   weaker and/or older model). The Zen route stays the best free option precisely
   because it is not a downgrade.
2. **Open weights make "run the decision model on the laptop" a real option** — 4B,
   Apache 2.0, a documented fast path at 1.7–1.9× the reference batching speed. It
   is the only way to get a decision model with **zero marginal cost and zero
   vendor dependency**, at 4B quality and with a local service to keep alive. Worth
   a spike only if the vendor-account surface (OpenCode + TypeSafe + Liquid +
   Perplexity) becomes the actual problem.

## Head-to-head: jev-1.13.0 (TypeSafe) vs pplx-decider-v1.3 vs Liquid d1.3

The three routes that need no new vendor work — jev and Liquid are already wired,
Perplexity is ~30 lines. Everything below is from the same AA board revision
(Decision Index v2.1, 28 models) unless marked otherwise.

| | **2. TypeSafe `jev-1.13.0`** | **3. `pplx-decider-v1.3`** | **4. Liquid `d1.3`** |
|---|---|---|---|
| Price /1M input | $0.042 | $0.02 | $0.02 |
| AA Decision Index | **57.5–58** (v1.0 board); its sibling **jev 1.14 = 66.2** on the current one | **70** — #10/28, median 67 | **not published**; predecessor d1.2 = 68.7, sibling d1.3-ultra = 76.4 (#2/28) |
| AA cost /1M tasks | $42 (1.13) / $156 (1.14) | $68 (#11) | $63.35 (d1.2) |
| AA latency | **127 ms** (1.13), 92 ms (1.14), 874 ms locally (n=1) | 289 ms | 150 ms (d1.2), 191 ms (d1.3-ultra) |
| Context | 32k direct / 64k on the relay | **256k** | 65,536 tokens per question |
| Questions / request | 128 | ≥1, ≤100 with grounding | 128 |
| Integration cost | **zero** — shipped, and fallback #1 | ~30 lines (provider branch + `PERPLEXITY_API_KEY`) | **zero** — shipped, fallback #2, unit-tested |
| Local evidence in this repo | gates seeded on jev; one verdict row (`noul=0.89`, 874 ms); ledger 0 rows | none | none (fallback path tested only) |
| Free route | **yes** — `jev-1.13-free` is the same canonical model | no (only the 4B has `:free`) | no |
| What it optimises | stability, speed, calibration continuity | accuracy per dollar | token budget per request |

Same-board standing, for scale (Dec 9 snapshot): SubQ Snap 1.3 76.9 · **d1.3-ultra
76.4** · Decider v1.3 **70** · Decider v1.2 69.8 · **d1.2 68.7** · **jev 1.14 66.2** ·
Gemini Decision 1 66 · Decider flash v1.3 64. Medians drift 67–68 between page
snapshots; read rank within a snapshot.

**Per-path verdict:**

- **Gates (`pretool-gate`, `stop-gate`): jev-1.13.0.** Not because it is the most
  accurate — it is the *least* accurate of the three on paper — but because the
  thresholds (0.70 / 0.50 / 0.70) were seeded from published jev implementations,
  it is the fastest of the three (92–127 ms vs 150–289 ms, and gates fire on
  **every tool call**, so latency is a per-turn tax), the free primary is the same
  canonical model so a fallback is not a behaviour change, and integration cost is
  zero. Calibration continuity beats an unpriced accuracy delta on a deny decision.
- **Bulk ranking (`jev_find`): Decider v1.3 on paper, pending the A/B.** It is the
  only one of the three with a *published* accuracy edge over jev's current model
  (70 vs 66 global, 70 vs 58 for the pinned version), it costs half as much, and
  256k context is 6× the 40 kB batch cap in headroom. Its costs are 289 ms latency
  (irrelevant for a scan) and a third vendor.
- **Liquid d1.3: keep as fallback #2, do not promote.** Same price as Decider,
  zero integration, 65,536 tokens of question budget — but it is the one contender
  with **no published score at all**, so "d1.3 is as good as Decider v1.3" is an
  assumption, not a measurement. Its family's evidence is genuinely strong
  (ultra at 76.4, d1.2 at 68.7), and a d1.3 near 69 at $0.02 would beat jev on
  every axis but latency. Measure it; don't assume it. (The d1.2 pin itself is
  measured — see [`liquid-d1.2-evaluation.md`](liquid-d1.2-evaluation.md): 23
  decisions, mean |Δprob| 0.157, 4/23 crossing 0.5, top-1 2/6. That is why the
  fallback order is TypeSafe-first; the open item is `d1.3`, not `d1.2`.)

**One flag before anyone bumps the pin to jev 1.14:** AA prices 1.14 at $156 per 1M
tasks against 1.13's $42 with the *same* $0.042/M list price — i.e. ~3.7× more
tokens per task, most likely heavier state/per-question assembly. The two numbers
come from different board revisions, so treat it as a warning rather than a fact:
if a call really consumes 3.7× the tokens, `jev_find` batches go from $0.00042 to
≈$0.0016 and the bulk economics change materially. Measure `usage.input_tokens` on
one real batch before moving the pin — the repo already records it in the ledger.

## Cost at this project's real ticket

Rate card: all decision models here bill **input only, output free**. Derived from
the published rates (not estimates). Decider columns added 2026-12-12 from the
Perplexity pricing page; all other figures unchanged.

| Workload unit | Tokens | Free (A) | jev $0.042 (B/C) | Liquid $0.02 (D) | Decider v1.3 $0.02 (J) | Decider flash $0.01 (J) |
|---|---|---|---|---|---|---|
| one verdict / summarize call | ≈1.1k | $0 | $0.000046 | $0.000022 | $0.000022 | $0.000011 |
| 1,000 verdict calls | ≈1.1M | $0 | $0.046 | $0.022 | $0.022 | $0.011 |
| one full `jev_find` batch (40 kB chars) | ≈10k | $0 | $0.00042 | $0.00020 | $0.00020 | $0.00010 |
| 1,000 `jev_find` batches | ≈10M | $0 | $0.42 | $0.20 | $0.20 | $0.10 |
| measured small call (291 in) | 291 | $0 | $0.0000122 | $0.0000058 | $0.0000058 | $0.0000029 |

Against the main model's cost of *reading those same bytes*, the decision model's
price is the overhead: 28 % at $0.042 vs DeepSeek-flash $0.15, 13 % at $0.02, 6 %
vs $0.66, 1.4 % vs $3.00. The free tier is the only one that makes the bulk path
pure profit. That — not the jev-vs-Liquid ratio — is the cost argument that
survives scrutiny.

## Recommended order

1. **P0 — DONE 2026-12-12: effective primary is explicit.** `env.example` and
   `jev-mcp-model-server` now state that a `TYPESAFE_API_KEY` in `~/.hermes/.env`
   silently moves the primary to paid jev, and that `JEV_PROVIDER=opencode` keeps
   `jev-1.13-free` first.
2. **P0 — DONE 2026-12-12: Liquid option recorded without adopting it.**
   `env.example`/`SKILL.md` note that `d1.3` shipped 2026-12-11 at the same $0.02
   with a 65,536-token question budget, so `d1.2` is the previous model, and the
   pin stays `d1.2` until the A/B includes `d1.3`.
3. **P1 — run the A/B before any promotion.** Add `d1.3`, `d1.3-ultra` and
   `jev-1.14` to `PRICE`, extend `QUERIES` to ≥25 (≥200 decisions), run with all
   three keys, keep the raw output in the repo. Pre-register the criteria below
   first; a run whose pass mark is chosen afterwards is not evidence.
4. **P1 — price the answered model in the report.** The ledger records the model
   that actually answered (`_USAGE["model"]`), but the report currently says
   "free tier: $0". A month of paid fallbacks would be reported as free. **Not
   verified end-to-end** — check `scripts/jev_analytics.py` against a fallback row
   before trusting any cost line.
5. **P2 — only if the A/B passes:** a per-path provider knob
   (`JEV_PROVIDER_FIND`) so bulk `jev_find` can ride Liquid `d1.3` while the gate
   path stays on jev-1.13.0. Do not build it speculatively.
6. **P2 — put Perplexity in the A/B as the third arm, not a spike.** The wire
   question is already answered: it is the System One body, so support is a ~30-line
   provider branch (`_provider_for` currently misclassifies it as `opencode`).
   Test `pplx-decider-v1.3` (versioned id only, never `-latest`) and, optionally, a
   fourth arm on `pplx-decider-flash-v1.3` at $0.01. **Grade flash on top-1
   agreement with jev, not on price**: it saves $0.00032 per batch, and one extra
   4 kB file read costs ≈$0.00015 — two worse picks erase the saving. Promote only
   on the same criteria as Liquid, and never above the bulk path.
7. **Never:** re-point the gate path (0.70/0.50/0.70) at an unmeasured model, or
   adopt a route that cannot be onboarded on demand (OpenRouter alpha, Command
   Code).

## Promotion criteria to pre-register (Liquid, Decider, or a jev pin bump)

| Criterion | Threshold | Why |
|---|---|---|
| valid/systemone-conformant answers | ≥ 99 % | a malformed answer is an `unscored` gap in `jev_find` and a skipped gate |
| median latency | ≤ 1.5 × jev's | jev local observation 874 ms; vendor claim 70–500 ms |
| mean \|Δprob\| vs jev | ≤ 0.10 | bounded ranking drift |
| 0.5-threshold crossings | ≤ 5 % | the gates live at 0.50 |
| top-1 agreement on `jev_find` queries | ≥ 90 % | the tool returns an order, not a score |
| `usage.input_tokens` per call | ≤ 1.2 × incumbent | jev 1.14 is priced at 3.7× the cost/task of 1.13 at the same list price, so token consumption must be measured, not assumed |
| gate-path eligibility | only after thresholds re-tuned on the challenger | `destructive=0.50` decides whether a command is denied |
| sample | ≥ 200 decisions, ≥ 25 queries, warm-up 20 calls excluded | 43 decisions cannot separate two models |
| rollback | a config change (`JEV_PROVIDER` / `JEV_MODEL`) | no code path may need editing to revert |

Until those numbers exist, the honest verdict on Liquid is **"not enough
evidence"**, not "equivalent" and not "worse".

## What I did not verify

- The one measured A/B that exists is the d1.2 run above
  ([`liquid-d1.2-evaluation.md`](liquid-d1.2-evaluation.md), 2026-11-28): real
  `scripts/jev_ab_liquid.py` output over 23 scored decisions, reproduced for
  $0.004301 against the published list prices (TypeSafe $0.002841 + Liquid
  $0.001460). This session did not re-run it — it needs `OPENCODE_*`,
  `TYPESAFE_*`, `LIQUID_*` keys and this session's key-presence check was blocked
  before it executed. Every price/limit other than that run's own `usage` comes
  from the vendor pages listed below, not from a call made here. Note the run's
  sample is below the promotion criteria in the previous section; it is accepted
  as the basis for keeping Liquid second, not as a gate for promoting anything.
- Zen's catalog advertises 64,000 context for `jev-1.13[-free]` while the
  TypeSafe registry lists 32,000 for the same canonical model. Treat **32k** as
  the portable floor; `jev_find`'s 40 kB char batch cap (≈10k tokens) fits either.
- `d1.3`-vs-`d1.3-ultra` question-type coverage is contradictory across two
  Liquid doc pages; do not design around `choice` with `order` on `d1.3` yet.
- Whether the analytics report prices a paid-fallback row correctly.

## Sources

- OpenCode Zen model catalog JSON — `https://opencode.ai/zen/v1/models` (jev-1.13 /
  jev-1.13-free: canonical `typesafe/jev-1.13.0`, 0.042 vs 0, context 64000).
- OpenCode Zen docs — `https://open-code.ai/en/docs/zen` (systemone protocol;
  free-model list; "not a promise of unlimited or permanent free inference").
- OpenCode Console models / Inference API — `https://dev.opencode.ai/docs/console/models`,
  `https://dev.opencode.ai/docs/console/api/inference` (jev-1.14, other decision
  models, `/inference/systemone/v1/systemone`).
- TypeSafe AI, "Introducing System One Models & Jev" — `https://typesafe.ai/blog/introducing-system-one-models-and-jev`
  ($0.042/MTok, output free, 70–500 ms, RLCD calibration).
- Pydantic AI model registry, Jev 1.13 / 1.14 — `https://pydantic.dev/models/list/jev-1.13/`,
  `https://pydantic.dev/models/list/jev-1.14/` (32k context).
- Vercel AI Gateway, TypeSafe Jev — `https://vercel.com/ai-gateway/models/typesafe-ai/jev`.
- Liquid AI, Hosted d1 Models — `https://docs.liquid.ai/lfm/models/d1.md`
  (d1.3 / d1.3-ultra / d1.2 pricing, 65,536-token question budget, 250,000 B text
  limit, 128 questions, input-only billing, deprecations).
- Liquid AI, Decision Models — `https://docs.liquid.ai/lfm/models/decision-models`,
  Decisions guide — `https://docs.liquid.ai/api/guides/decisions` (question types).
- Liquid AI d1.2 launch — `https://www.liquid.ai/blog/d1-2` ($0.02 / $0.042, endpoint).
- d1.3 release coverage — `https://www.orcarouter.ai/blog/liquid-ai-d1-3-release`
  (live 2026-12-11 at $0.02, 65,536/question, 128 questions).
- jev-harness 0.1.12 (third-party, route landscape only) —
  `https://pypi.org/project/jev-harness/0.1.12/` (Vercel gateway, OpenRouter alpha,
  Command Code free deal, local heuristic).
- Google, "Gemini Decisions API" — `https://blog.google/innovation-and-ai/technology/developers-tools/gemini-decisions-api/`
  (Gemini Decision 1, $0.10/M, 150–250 ms, `noul`/`choice`/`score`).
- Gemini API docs — `https://aistudio.google.com/docs/decisions-api`,
  `https://aistudio.google.com/docs/models/gemini-decision-1`,
  `https://aistudio.google.com/learn/getting-started-with-gemini-decisions-api`
  (`POST /v1beta/decisions`, `input` body field, 262,144 ctx, 1–1,000 questions,
  free-tier rate limits).
- OpenCode Console model list — `https://dev.opencode.ai/docs/console/models`
  (`gemini-decision-1` on `/inference/systemone/v1/systemone`: "same System One
  request as Jev"; $0.10 input / free output; GPT-6 Luna Decision $0.10–$0.20).
- Artificial Analysis — `https://artificialanalysis.ai/decision-models/gemini-decision-1`
  (index 66, below the 68 median, 211 ms, $345 per 1M tasks) and
  `https://artificialanalysis.ai/articles/artificial-analysis-decision-index`
  (Jev 1.13 at 58 / $42 / 0.13 s on the v1.0 board; Claude Haiku 5.5 at 61 /
  $184 / 1.4 s), `https://artificialanalysis.ai/decision-models/pplx-decider-v1-3`
  (index 70, #10/28, $0.02/M, $68 per 1M tasks, 289 ms).
- Perplexity Decisions — `https://docs.perplexity.ai/docs/decisions/decisions.md`
  (request/response shapes, `noul`/`choice`/`score`/`locate`, 256K context,
  8 images/question, threshold jitter, `-latest` alias drift, Decider for Mac),
  `https://docs.perplexity.ai/api-reference/decisions-post.md` (OpenAPI: endpoint,
  auth via `Authorization: Bearer`, `413`/`429`, rate-limit headers),
  `https://docs.perplexity.ai/docs/getting-started/pricing.md` ($0.02 / $0.01,
  output free, no per-request fee), `https://docs.perplexity.ai/docs/resources/changelog`
  (v1.3 release, Decider for Mac on v1.2).
- Decider flash v1.3 — `https://artificialanalysis.ai/decision-models/pplx-decider-flash-v1-3`
  (index 64, #19/28, median 67; $34 per 1M tasks, #2/28; 178 ms; $0.01/M, 262k),
  `https://huggingface.co/perplexity-ai/pplx-decider-flash-v1.3` (open weights,
  Apache 2.0, distilled from the 27B, fast-path notes),
  `https://pydantic.dev/models/list/pplx-decider-flash-v1.3/` (AA 64, Jev Decision
  Index 55.1, Pydantic decision suite 69.3 % vs 80.3 % median; Perplexity's own
  "ahead on multilingual, behind in finance/programming/law"),
  `https://openrouter.ai/perplexity/pplx-decider-flash-v1.3:free` (free variant),
  `https://benchgap.net/model/pplx-decider-flash-v1-3` (per-axis Decision Index:
  knowledge 38.9, retrieval 66.4, tools 77.1, language 62.1, arts 46.9).
- Decision Index v2.1 leaderboard as published (Dec 9, 2026 snapshot, 28 models) —
  `https://benchlm.ai/benchmarks/artificial-analysis-decision-index`
  (SubQ Snap 1.3 76.9 · d1.3-ultra 76.4/$133/191 ms · Decider v1.3 70 · Decider
  v1.2 69.8 · d1.2 68.7/$63.35/150 ms · jev 1.14 66.2/$156/92 ms · flash 64/$34/178 ms).
- Jev 1.14 — `https://artificialanalysis.ai/decision-models/jev-1-14` (66, below
  median 68; $156/1M tasks; 92 ms; 64k; $0.042/M — the cost-per-task flag).
- `d1.3` has no published index/latency/cost — `https://alphasignal.ai/news/liquid-ai-releases-d1-3-to-make-structured-ai-decisions-faster-and-cheaper`
  ("exact pricing, latency, and context limits for d1.3 have not been published";
  "equivalent results for d1.3 are needed before making a direct quality or cost
  comparison") and `https://docs.liquid.ai/lfm/models/d1.md` for price/limits.
- Raw v2.1 payload reading — `https://modelsystem.one/news/liquid-d1-3-ultra/`
  (d1.3-ultra 76.434, d1.2 68.695/$63.35/150.05 ms, Jev 1.14 66.234/$156.23/92.05 ms).
- **Local:** [`liquid-d1.2-evaluation.md`](liquid-d1.2-evaluation.md) (2026-11-28,
  Accepted) — the measured d1.2 A/B (23 decisions, mean |Δprob| 0.157, 4/23
  crossing 0.5, top-1 2/6) behind the TypeSafe-first fallback order; this is the
  measured counterpart to this document's per-path verdict, and where the
  fallback order is justified. See also
  [`configuration.md`](configuration.md) for provider routing and env vars.
- Local code: `mcp/jev/server.py` (`_resolve_jev_target` 441-472, `_systemone_post`
  662-800, `_FIND_BATCH_CHARS` 959, `jev_find` 1140-1300), `hooks/lib/gates.py`
  (thresholds 37-38), `hooks/claude-codex-jev-verdict.py` (threshold 4000),
  `docs/token-savings.md` (291 in / 21 out measured),
  `~/.hermes/profiles/dev/logs/jev-verify.jsonl` (874 ms row).
