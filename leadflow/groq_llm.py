"""OpenAI-compatible chat backend (used for Groq). Standard library only; key from GROQ_API_KEY.
Rate limits (HTTP 429) are waited out HERE (honouring Retry-After) so that throttling can never exhaust the
pipeline's retries and silently push leads onto the rules fallback during an evaluation run."""
import json, os, socket, time, urllib.error, urllib.request
from .llm import PROMPT_DIR

URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1/chat/completions")
MIN_INTERVAL = float(os.getenv("GROQ_MIN_INTERVAL_S", "2.0"))   # spacing between calls (free-tier friendly)
MAX_WAIT = 90                                                   # longer than this = quota exhausted, stop loudly


class GroqLLM:
    def __init__(self, model: str, prompt_version: str, timeout: float = 30.0):
        self.model, self.prompt_version, self.timeout = model, prompt_version, timeout
        self.name = f"groq:{model}"
        self.system = (PROMPT_DIR / f"{prompt_version}.md").read_text(encoding="utf-8")
        self.key = os.environ["GROQ_API_KEY"]
        self._last = 0.0

    def extract(self, text, repair_hint=None):
        body = text.replace("</lead_message>", "")
        user = f"<lead_message>\n{body}\n</lead_message>" + (f"\n\n{repair_hint}" if repair_hint else "")
        payload = {"model": self.model, "temperature": 0, "max_tokens": 1200,
                   **({"reasoning_effort": "low"} if "gpt-oss" in self.model else {}),
                   "response_format": {"type": "json_object"},
                   "messages": [{"role": "system", "content": self.system}, {"role": "user", "content": user}]}
        data = None
        for attempt in range(8):
            time.sleep(max(0.0, self._last + MIN_INTERVAL - time.time()))
            self._last = time.time()
            req = urllib.request.Request(URL, data=json.dumps(payload).encode(), method="POST",
                                         headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                                                  "User-Agent": "leadflow-agent/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    data = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    try:
                        wait = float(e.headers.get("Retry-After") or 0)
                    except ValueError:
                        wait = 0.0
                    wait = wait or min(5 * 2 ** attempt, 60)
                    if wait > MAX_WAIT:
                        raise RuntimeError(f"Groq rate limit: asked to wait {wait:.0f}s (daily quota?). Try later or a smaller model.") from e
                    print(f"  [groq] rate limited, waiting {wait:.0f}s ...", flush=True)
                    time.sleep(wait + 0.5)
                    continue
                if e.code in (500, 502, 503, 504):
                    raise ConnectionError(f"HTTP {e.code}") from e
                raise RuntimeError(f"Groq HTTP {e.code}: {e.read()[:200]!r}") from e
            except (socket.timeout, TimeoutError) as e:
                raise TimeoutError(str(e)) from e
            except urllib.error.URLError as e:
                raise ConnectionError(str(e)) from e
        if data is None:
            raise RuntimeError("Groq: still rate limited after 8 attempts")
        u = data.get("usage", {})
        return data["choices"][0]["message"]["content"], u.get("prompt_tokens", 0), u.get("completion_tokens", 0)
