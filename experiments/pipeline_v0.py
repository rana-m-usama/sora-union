"""V0 single-call architecture — KEPT FOR THE FAILURE NARRATIVE.

Asks one prompt to produce both the CRM JSON and the email in a single
response. This is the architecture I tried first. It fails because the
email is not constrained to facts in the JSON — the model regenerates
details directly from the transcript and ends up referencing things that
either aren't in the payload, or that contradict the payload's null fields.

DO NOT USE for real output. Run from the repo root with:
    uv run python experiments/pipeline_v0.py transcripts/messy_negotiation.txt

The captured failure run is at experiments/v0_output_messy.txt — see the
"Prepare competitive comparison sheet" action item, which the prospect
explicitly declined ("No, I don't think so") in the transcript.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from anthropic import Anthropic  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

from schema import CrmPayload  # noqa: E402

load_dotenv()

MODEL = "claude-sonnet-4-6"


SINGLE_CALL_SYSTEM = """You are a sales operations assistant. Read the call transcript and produce TWO things in one response:

1. A CRM payload as JSON, conforming to the provided schema. For MEDDIC fields, return null when the call doesn't cover them.
2. A short follow-up email from the rep (Sarah Chen) to the prospect, in a direct, action-oriented voice. Three short paragraphs max. Sign off as "Sarah".

Return BOTH artifacts in this exact format:

```json
<the CRM payload JSON>
```

---

<the email, with a Subject: line on top>

Do not include any other prose.
"""


def run_v0(transcript_path: Path) -> tuple[str, str]:
    transcript = transcript_path.read_text()
    call_id = transcript_path.stem
    schema_str = CrmPayload.model_json_schema()

    client = Anthropic()
    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        system=SINGLE_CALL_SYSTEM,
        messages=[
            {
                "role": "user",
                "content": (
                    f"Call ID: {call_id}\n\n"
                    f"JSON schema for the CRM payload:\n```\n{schema_str}\n```\n\n"
                    f"Transcript:\n---\n{transcript}\n---"
                ),
            }
        ],
    )

    raw = "\n".join(b.text for b in response.content if b.type == "text")

    if "---" in raw:
        json_part, email_part = raw.split("---", 1)
    else:
        json_part, email_part = raw, ""

    return json_part.strip(), email_part.strip()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python pipeline_v0.py <transcript.txt>", file=sys.stderr)
        raise SystemExit(1)
    json_str, email_str = run_v0(Path(sys.argv[1]))
    print("=" * 72)
    print("V0 RAW JSON OUTPUT (no validation, no grounding constraint)")
    print("=" * 72)
    print(json_str)
    print()
    print("=" * 72)
    print("V0 EMAIL OUTPUT — compare to JSON above; look for ungrounded claims")
    print("=" * 72)
    print(email_str)
