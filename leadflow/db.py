"""SQLite CRM (Supabase/Postgres-compatible schema). Includes retry, error queue and PII masking."""
import contextlib, json, os, re, sqlite3, time
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads(
 id TEXT PRIMARY KEY, source TEXT, name TEXT, email TEXT, phone TEXT, ig_handle TEXT, company TEXT,
 extracted TEXT, score TEXT, reason TEXT, confidence REAL, signals TEXT,
 status TEXT NOT NULL, status_at TEXT, owner TEXT, last_action TEXT, handover_reason TEXT,
 msg_count INTEGER DEFAULT 0, clarified INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS identities(kind TEXT, value TEXT, lead_id TEXT, PRIMARY KEY(kind, value));
CREATE TABLE IF NOT EXISTS events(idem_key TEXT PRIMARY KEY, lead_id TEXT, state TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS inbound(id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, ts TEXT, source TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, ts TEXT, kind TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT, ts TEXT, channel TEXT, template TEXT, body TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, lead_id TEXT, input_masked TEXT,
 model_output TEXT, decision TEXT, action TEXT, model TEXT, prompt_version TEXT);
CREATE TABLE IF NOT EXISTS error_queue(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, stage TEXT, payload TEXT, error TEXT);
"""
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def mask_pii(text: str) -> str:
    text = _EMAIL.sub(lambda m: m.group()[0] + "***@***", text or "")
    return re.sub(r"\d(?:[\s-]?\d){7,}", lambda m: "*" * (len(m.group()) - 2) + m.group()[-2:], text)


class DB:
    def __init__(self, path=":memory:", clock=None, error_file=None):
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.error_file = error_file or os.getenv("ERROR_FILE", "error_queue.jsonl")
        self.fail_writes = 0  # test hook: simulate CRM write failures

    def now(self) -> str:
        return self.clock().isoformat(timespec="seconds")

    def write(self, sql, params=(), retries=3):
        for i in range(retries):
            try:
                if self.fail_writes > 0:
                    self.fail_writes -= 1
                    raise sqlite3.OperationalError("injected CRM write failure")
                return self.conn.execute(sql, params)
            except sqlite3.OperationalError:
                if i == retries - 1:
                    raise
                time.sleep(0.02 * 2 ** i)

    def q(self, sql, params=()):
        return self.conn.execute(sql, params).fetchall()

    def one(self, sql, params=()):
        return self.conn.execute(sql, params).fetchone()

    @contextlib.contextmanager
    def tx(self):
        self.conn.execute("BEGIN")
        try:
            yield
            self.conn.execute("COMMIT")
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise

    def hist(self, lead_id, kind, detail):
        self.write("INSERT INTO history(lead_id,ts,kind,detail) VALUES(?,?,?,?)",
                   (lead_id, self.now(), kind, mask_pii(json.dumps(detail, default=str))))

    def audit(self, lead_id, input_text, model_output, decision, action, model, prompt_version):
        self.write("INSERT INTO audit(ts,lead_id,input_masked,model_output,decision,action,model,prompt_version)"
                   " VALUES(?,?,?,?,?,?,?,?)",
                   (self.now(), lead_id, mask_pii(input_text)[:1500], mask_pii(str(model_output))[:1500],
                    json.dumps(decision, default=str), action, model, prompt_version))

    def enqueue_error(self, stage, payload, error):
        """Error queue: DB first, JSONL file as last resort if the CRM itself is down."""
        rec = {"ts": self.now(), "stage": stage, "payload": mask_pii(json.dumps(payload, default=str))[:2000],
               "error": str(error)[:500]}
        try:
            self.conn.execute("INSERT INTO error_queue(ts,stage,payload,error) VALUES(?,?,?,?)",
                              (rec["ts"], stage, rec["payload"], rec["error"]))
        except Exception:
            with open(self.error_file, "a") as f:
                f.write(json.dumps(rec) + "\n")
