"""LLM backends. Provider-agnostic interface: extract(text, repair_hint) -> (raw_json_text, in_tokens, out_tokens)."""
import os
from pathlib import Path
from .rules_llm import RulesLLM

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"


class AnthropicLLM:
    def __init__(self, model: str, prompt_version: str, timeout: float = 20.0):
        import anthropic  # lazy: only needed for real runs (ANTHROPIC_API_KEY from env)
        self._anthropic = anthropic
        self.client = anthropic.Anthropic(timeout=timeout)
        self.model, self.prompt_version = model, prompt_version
        self.name = f"anthropic:{model}"
        self.system = (PROMPT_DIR / f"{prompt_version}.md").read_text(encoding="utf-8")

    def extract(self, text, repair_hint=None):
        body = text.replace("</lead_message>", "")
        user = f"<lead_message>\n{body}\n</lead_message>" + (f"\n\n{repair_hint}" if repair_hint else "")
        try:
            r = self.client.messages.create(model=self.model, max_tokens=600, system=self.system,
                                            messages=[{"role": "user", "content": user}])
        except self._anthropic.APITimeoutError as e:
            raise TimeoutError(str(e)) from e
        except self._anthropic.APIConnectionError as e:
            raise ConnectionError(str(e)) from e
        raw = "".join(b.text for b in r.content if b.type == "text")
        return raw, r.usage.input_tokens, r.usage.output_tokens


def load_llm(spec: str):
    """'rules-v1' | 'rules-v2' | 'anthropic:<model>:<prompt_version>' e.g. anthropic:claude-haiku-5-5:extract_v2"""
    if spec.startswith("rules-"):
        return RulesLLM(spec.split("-", 1)[1])
    kind, model, pv = spec.split(":")
    if kind == "groq":
        from .groq_llm import GroqLLM
        return GroqLLM(model, pv)