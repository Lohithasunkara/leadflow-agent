"""Central configuration. Secrets come from environment variables only."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # --- scoring / routing assumptions (defended in README) ---
    hot_threshold: int = 70
    warm_threshold: int = 35
    guard_band: int = 60            # warm-tier leads at/above this go to a human (hot-recall guard)
    low_confidence: float = 0.55    # below this -> human review
    min_budget_inr: int = 50_000    # smallest project this services business takes on
    # --- follow-up rules ---
    max_auto_messages: int = 3      # per lead, lifetime (clarify + action + one escalation)
    clarify_timeout_hours: int = 24
    # --- reliability ---
    llm_max_attempts: int = 4       # transient retries + repair retries combined
    delivery_retries: int = 3
    backoff_s: float = float(os.getenv("RETRY_BACKOFF_S", "0.5"))
    # --- links used in approved templates (never invented by the model) ---
    booking_url: str = os.getenv("BOOKING_URL", "https://meet.example.com/prewise-consult")
    portfolio_url: str = os.getenv("PORTFOLIO_URL", "https://example.com/prewise-portfolio")
    # --- cost accounting (USD per million tokens); set from your provider's price page ---
    price_in_per_mtok: float = float(os.getenv("LLM_PRICE_IN_PER_MTOK", "0"))
    price_out_per_mtok: float = float(os.getenv("LLM_PRICE_OUT_PER_MTOK", "0"))
