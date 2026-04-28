"""Two-pass workflow: extract -> validate (retry once) -> draft email.

No agent loop, no tools beyond a single forced tool_use to shape JSON.
The only feedback loop here is the Pydantic-validation retry, which is
bounded at 1.
"""

from __future__ import annotations

from pathlib import Path

from anthropic import Anthropic
from pydantic import ValidationError

from prompts import SYSTEM_EMAIL, SYSTEM_EXTRACT
from schema import CrmPayload

MODEL = "claude-sonnet-4-6"  # Default; switch to "claude-opus-4-7" if extraction quality is poor.

_client: Anthropic | None = None


def _get_client() -> Anthropic:
    global _client
    if _client is None:
        _client = Anthropic()
    return _client


def _extract_tool_definition() -> dict:
    """Tool schema mirrors CrmPayload. We force the model to call this tool,
    which gives us structured JSON without prompt-engineering for it."""
    schema = CrmPayload.model_json_schema()
    return {
        "name": "submit_crm_payload",
        "description": "Submit the structured CRM update extracted from the call transcript.",
        "input_schema": schema,
    }


def extract(transcript: str, call_id: str, max_retries: int = 1) -> CrmPayload:
    client = _get_client()
    tool = _extract_tool_definition()

    user_content = (
        f"Call ID: {call_id}\n\n"
        f"Transcript:\n---\n{transcript}\n---\n\n"
        "Extract the CRM payload by calling the submit_crm_payload tool. "
        "Apply the quote-or-null rule strictly."
    )

    messages = [{"role": "user", "content": user_content}]
    last_error: str | None = None

    for attempt in range(max_retries + 1):
        if last_error:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"Your previous tool call failed schema validation:\n{last_error}\n\n"
                        "Call submit_crm_payload again with corrected input. "
                        "Remember: if a value is non-null, evidence must be a direct transcript quote; "
                        "if a value is null, confidence must be 'low' and evidence must be null."
                    ),
                }
            )

        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_EXTRACT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=[tool],
            tool_choice={"type": "tool", "name": "submit_crm_payload"},
            messages=messages,
        )

        tool_use_block = next(
            (b for b in response.content if b.type == "tool_use"),
            None,
        )
        if tool_use_block is None:
            raise RuntimeError("Model did not call submit_crm_payload tool.")

        try:
            payload = CrmPayload.model_validate(tool_use_block.input)
            return payload
        except ValidationError as e:
            last_error = str(e)
            messages.append(
                {
                    "role": "assistant",
                    "content": response.content,
                }
            )
            if attempt == max_retries:
                raise
    raise RuntimeError("unreachable")


def draft_email(payload: CrmPayload) -> str:
    client = _get_client()
    payload_json = payload.model_dump_json(indent=2)

    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=[
            {
                "type": "text",
                "text": SYSTEM_EMAIL,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[
            {
                "role": "user",
                "content": (
                    "CRM payload extracted from the call:\n```json\n"
                    f"{payload_json}\n```\n\n"
                    "Draft the follow-up email per the voice guide and grounding rule."
                ),
            }
        ],
    )

    text_blocks = [b.text for b in response.content if b.type == "text"]
    return "\n".join(text_blocks).strip()


def write_crm(payload: CrmPayload, out_dir: Path) -> Path:
    """Fake CRM write — dumps JSON to disk. In production this is a Salesforce
    or HubSpot API call; the contract (CrmPayload) is the same."""
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{payload.call_id}.json"
    out_path.write_text(payload.model_dump_json(indent=2))
    return out_path


def process(transcript_path: Path, out_dir: Path) -> tuple[CrmPayload, str, Path]:
    transcript = transcript_path.read_text()
    call_id = transcript_path.stem
    payload = extract(transcript, call_id)
    email = draft_email(payload)
    written_to = write_crm(payload, out_dir)
    return payload, email, written_to
