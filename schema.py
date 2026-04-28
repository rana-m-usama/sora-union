"""CRM payload schema. Single source of truth for extraction output.

The MeddicField shape (value + confidence + evidence) is the load-bearing
design choice: by requiring `evidence` to be a direct transcript quote (or
forcing `value` to null), we make hallucination structurally hard rather
than relying on the model to behave.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class DealStage(str, Enum):
    DISCOVERY = "Discovery"
    DEMO = "Demo"
    PROPOSAL = "Proposal"
    NEGOTIATION = "Negotiation"
    CLOSED_WON = "Closed-Won"
    CLOSED_LOST = "Closed-Lost"


class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class MeddicField(BaseModel):
    """A MEDDIC field with explicit uncertainty.

    Quote-or-null rule: if `value` is non-null, `evidence` MUST contain a
    direct quote from the transcript supporting it. If the call doesn't
    cover the field, `value` is null and `confidence` is "low".
    """

    value: Optional[str] = Field(
        description="Extracted value, or null if the transcript does not cover this field."
    )
    confidence: Confidence = Field(
        description='"high" only when stated explicitly; "low" when value is null or inferred weakly.'
    )
    evidence: Optional[str] = Field(
        description="Direct quote from the transcript. Null only when value is also null."
    )

    @model_validator(mode="after")
    def _quote_or_null(self) -> "MeddicField":
        if self.value is not None and not self.evidence:
            raise ValueError("evidence (transcript quote) is required when value is non-null")
        if self.value is None and self.confidence != Confidence.LOW:
            raise ValueError("confidence must be 'low' when value is null")
        return self


class Meddic(BaseModel):
    metrics: MeddicField = Field(description="Quantified business impact / success criteria.")
    economic_buyer: MeddicField = Field(description="Person with budget authority.")
    decision_criteria: MeddicField = Field(description="How the prospect will evaluate vendors.")
    decision_process: MeddicField = Field(description="Steps and timeline for reaching a decision.")
    identify_pain: MeddicField = Field(description="Specific problem driving the evaluation.")
    champion: MeddicField = Field(description="Internal advocate selling on our behalf.")


class ActionItem(BaseModel):
    owner: str = Field(description='"rep", "prospect", or a named person from the call.')
    task: str
    due_date: Optional[str] = Field(
        default=None,
        description="ISO date or relative phrase as quoted (e.g. 'next Tuesday').",
    )


class CrmPayload(BaseModel):
    call_id: str = Field(description="Slug derived from transcript filename.")
    deal_stage: DealStage
    deal_stage_evidence: str = Field(description="Direct quote supporting the stage classification.")
    blockers: list[str] = Field(default_factory=list)
    competitors_mentioned: list[str] = Field(default_factory=list)
    action_items: list[ActionItem] = Field(default_factory=list)
    meddic: Meddic
    notes: str = Field(
        default="",
        description="Anything notable that didn't fit a structured field.",
    )
