# experiments/ — what didn't work

This is the architecture I built first. It's preserved here for the video walkthrough's "Iteration & Learning" section.

## V0: single-call architecture

`pipeline_v0.py` asks one prompt to return both the CRM JSON payload and the follow-up email in a single response. Conceptually clean — one round-trip, less code.

It fails because the email is generated alongside the JSON, not from it. The model has the full transcript in context while writing the email and freely pulls in details the structured payload would have flagged as null or unsupported.

## The captured failure

`v0_output_messy.txt` is a real run against `transcripts/messy_negotiation.txt`. Compare to the v2 (two-pass) output on `main`.

The prospect James says, near the end of the call:

> Sarah: Anything I can send over in the meantime that would help — a comparison sheet against Workday, or —
> James: No, I don't think so. Let's just talk next week.

V0 produced this action item anyway:

> "Prepare competitive comparison sheet (Sora vs. Workday) to have ready if James requests it"

…and the email then offers it: "I'm happy to put together a focused side-by-side if it becomes useful — just say the word."

This is exactly the failure mode I was worried about. It isn't a screaming hallucination; it's the model being helpful in a direction the prospect explicitly closed. A sales manager reading the CRM update would think NorthStar is open to a comparison conversation. They aren't.

## The fix on `main`

Two-pass:
1. Extract structured JSON. Validate with Pydantic.
2. Draft the email **with the validated JSON as the only input** — the transcript is no longer in context.

The email can no longer reference anything the extraction step rejected. The "comparison sheet" line vanishes.

## Why this is in the repo

To make the iteration story verifiable on video, not story-told. `git log --all --oneline` shows the branch; running `uv run python experiments/pipeline_v0.py transcripts/messy_negotiation.txt` reproduces the failure live.
