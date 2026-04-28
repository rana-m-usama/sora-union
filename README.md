# Sales call transcript → CRM update + follow-up email

A small agent workflow that takes a sales call transcript and produces:

1. A structured CRM payload (deal stage, MEDDIC fields, blockers, competitors, action items) as JSON.
2. A drafted follow-up email in the rep's voice, **grounded in the CRM payload** — it can only reference facts the extraction step endorsed.

Built as a take-home for a Forward Deployed Engineer role. Time spent: ~4 hours.

## Setup

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/). Tested on macOS.

```bash
git clone <this-repo> && cd sora-union
uv sync
cp .env.example .env   # then paste your ANTHROPIC_API_KEY
```

## Run

```bash
uv run python process_call.py transcripts/clean_discovery.txt
uv run python process_call.py transcripts/messy_negotiation.txt
```

Each run prints the validated CRM payload and the drafted email to stdout, and writes `out/<call_id>.json` as the simulated CRM write.

Two transcripts ship with the repo:

- `transcripts/clean_discovery.txt` — a well-run discovery call. Extraction should populate most MEDDIC fields with high confidence and direct quotes.
- `transcripts/messy_negotiation.txt` — an ambiguous late-stage check-in where the prospect hedges. Extraction should return `null` for `economic_buyer` and `decision_criteria`, with `low` confidence and a `notes` field that surfaces soft signals (a potential anti-champion, deal momentum risk).

The point of the messy fixture is to show the system being honest about what it doesn't know.

## Design

### Two-pass workflow, not a tool-using agent

```
transcript.txt
    │
    ▼
[Pass 1: EXTRACT]   Claude + forced tool_use → structured JSON
    │
    ├── Pydantic validation → retry once on failure
    ▼
[Pass 2: DRAFT EMAIL]   Claude with the validated payload as input
    │
    ▼
[Fake CRM write]   json.dump → out/<call_id>.json
```

I considered three architectures:

- **Single LLM call** returning both payload and email. Tried this first — see [`experiments/`](experiments/). The email pulls details directly from the transcript and references things the structured payload doesn't endorse. A real failure: V0 produced a "send a Workday comparison sheet" action item even though the prospect explicitly declined that on the call.
- **Two-pass with the email reading only the validated JSON.** The email cannot reference anything the extraction step rejected. This is what's on `main`.
- **Tool-using agent loop** with `write_to_crm` and `lookup_voice_examples` tools. Rejected — the only real branch point is JSON validation, which a deterministic Pydantic retry handles more reliably than an LLM self-correction loop. The "tools" would have been theater.

### The load-bearing prompt rule

Every MEDDIC field returns `{value, confidence, evidence}` where:

- `evidence` MUST be a direct transcript quote when `value` is non-null.
- `value` MUST be null when no supporting quote exists; `confidence` is then forced to `"low"`.

This is enforced both by the system prompt and by a Pydantic `model_validator`. If the model returns a value without evidence, validation fails and the retry includes the validator error message in the next prompt.

### Other choices

- **Forced `tool_use`** with a single `submit_crm_payload` tool. Cleanest way to get structured JSON without prompt-engineering for it.
- **Prompt caching** (`cache_control: ephemeral`) on both system prompts. They're the most expensive tokens and reused across runs and across the validation-retry path.
- **`claude-sonnet-4-6`** by default. Switch the `MODEL` constant in `pipeline.py` to `claude-opus-4-7` if extraction quality on harder transcripts isn't sufficient.

## What I deliberately did not build

- **Real Salesforce/HubSpot integration.** The fake JSON write is the deliverable. The contract (`CrmPayload` in `schema.py`) is what a real adapter would consume.
- **A web UI.** A CLI demos the artifact more directly than a wrapper around it.
- **An eval harness.** Mentioned in "Limitations" — would be the first thing I'd build next.
- **Audio ingestion / diarization.** Input is text.
- **Cross-call deal-state tracking.** Each call is processed independently.
- **Auth, multi-tenant config, per-rep settings.** None of these exist.

## Limitations

These are real and worth flagging up front:

- **`evidence` quotes are model-claimed, not verified.** Nothing checks that the quoted string actually appears in the transcript verbatim. A real version would do exact-substring matching and reject quotes that don't match.
- **No eval set.** I ran the system maybe a dozen times across two transcripts. There are no precision/recall numbers on MEDDIC extraction. For real deployment you'd want ~50 labeled calls and a regression suite.
- **MEDDIC is opinionated and hardcoded.** Some teams use MEDDPICC, BANT, or custom frameworks. Schema would need to be configurable per-tenant.
- **Voice matching is performative.** One example email in a system prompt. Real voice matching needs per-rep historical email data.
- **Confidence scores are model self-reports.** Directional, not calibrated.
- **Single-shot extraction is fragile on long calls.** A 90-minute transcript may exceed the model's effective attention. Production would need chunked extraction with a reduce step.
- **No human-in-the-loop on the email.** The drafted email is shown; in production it should require approval before sending.
- **No PII handling.** Transcripts contain names, financials, internal strategy. Production needs redaction, retention, and access control.

## Where I'd take this next (rough order)

1. Eval harness on a labeled set of transcripts. Track MEDDIC field-level precision/recall and email-grounding score across model versions.
2. Verified citations: exact-substring match the `evidence` quote against the transcript; reject the field if the quote can't be located.
3. Real CRM webhook (Salesforce or HubSpot) replacing the JSON write.
4. Multi-call deal-state tracking — current state is per-call, but a deal is a sequence of calls.
5. Configurable extraction frameworks (MEDDIC / MEDDPICC / BANT / custom) per tenant.

## Repository layout

```
sora-union/
├── process_call.py        # CLI entrypoint
├── pipeline.py            # extract() → draft_email() → write_crm()
├── prompts.py             # SYSTEM_EXTRACT, SYSTEM_EMAIL
├── schema.py              # Pydantic CrmPayload (the contract)
├── transcripts/           # 2 hand-written synthetic fixtures
├── out/                   # fake CRM writes land here (gitignored)
├── experiments/           # the v0 single-call failure, kept on a branch
└── README.md
```

## Iteration story

The `experiment/single-call-failure` branch contains the first architecture I tried. `experiments/v0_output_messy.txt` is the captured run that pushed me to split into two passes. See [`experiments/README.md`](experiments/README.md).
