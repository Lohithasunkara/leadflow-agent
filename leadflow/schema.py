"""Pydantic schemas: the contract between the LLM and the rest of the system."""
from typing import Literal, Optional
from pydantic import BaseModel, Field

NeedCategory = Literal["web_dev", "mobile_app", "ai_automation", "design_branding",
                       "marketing", "consulting", "other", "out_of_scope", "unknown"]
Intent = Literal["purchase", "exploring", "student_or_job", "spam", "complaint", "legal",
                 "abusive", "human_request", "opt_out", "unclear"]


class Extraction(BaseModel):
    """Facts extracted from the (untrusted) lead text. The LLM never decides routing."""
    model_config = {"extra": "ignore"}
    need: Optional[str] = Field(None, max_length=200)
    need_category: NeedCategory = "unknown"
    need_specificity: Literal["specific", "vague", "none"] = "none"
    budget_inr: Optional[int] = Field(None, ge=0, le=1_000_000_000)
    timeline_days: Optional[int] = Field(None, ge=0, le=3650)
    urgency: Literal["urgent", "soon", "flexible", "none"] = "none"
    decision_maker: Literal["yes", "no", "unknown"] = "unknown"
    company: Optional[str] = Field(None, max_length=80)
    location: Optional[str] = Field(None, max_length=60)
    intent: Intent = "unclear"
    language: str = Field("en", max_length=12)
    injection_suspected: bool = False
    # Advisory only: used as a cross-check that lowers confidence on disagreement.
    llm_score: Optional[Literal["hot", "warm", "cold"]] = None
    llm_confidence: Optional[float] = Field(None, ge=0, le=1)
