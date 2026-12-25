"""Pluggable LLM providers with a replayable on-disk record of every real call.

gemini   : Google Gemini API. Reads GEMINI_API_KEY from the environment and sends it as a header.
local    : any GGUF model through llama-cpp-python (set LOCAL_GGUF to the file path).
recorded : replays responses saved from earlier REAL runs. It never invents text; an unseen prompt is an error."""
import datetime, hashlib, json, os, pathlib, re, threading, time, urllib.error, urllib.request

class LLMError(RuntimeError): pass

class LLM:
    provider = "base"; model = ""
    def __init__(self, record=None):
        self.record = pathlib.Path(record) if record else None; self.live_calls = self.replayed = 0; self.cache = {}; self.lock = threading.Lock()
        if self.record and self.record.exists():
            for line in self.record.read_text(encoding="utf-8").splitlines():
                r = json.loads(line); self.cache[r["key"]] = r
    def key(self, prompt): return hashlib.sha256(f"{self.model}\n{prompt}".encode()).hexdigest()[:24]
    def ask(self, prompt):
        k = self.key(prompt)
        if k in self.cache: self.replayed += 1; return self.cache[k]["response"]
        text, version = self._call(prompt)
        with self.lock:
            self.live_calls += 1
            r = dict(key=k, model=self.model, served_by=version, date=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"), response=text); self.cache[k] = r
            if self.record:
                self.record.parent.mkdir(exist_ok=True)
                with self.record.open("a", encoding="utf-8") as f: f.write(json.dumps(r) + "\n")
        return text
    def ask_json(self, prompt):
        text = self.ask(prompt); m = re.search(r"\{.*\}", re.sub(r"<think>.*?</think>", "", text, flags=re.S), re.S)
        try: out = json.loads(m.group(0)) if m else None
        except json.JSONDecodeError: out = None
        return out if isinstance(out, dict) else None

class Gemini(LLM):
    provider = "gemini"
    def __init__(self, model="gemini-3.1-flash-lite", record=None, min_interval=4.2):
        super().__init__(record); self.model, self.min_interval, self.next = model, min_interval, 0.0; self.pace = threading.Lock()
    def _call(self, prompt):
        key = os.environ.get("GEMINI_API_KEY")
        if not key: raise LLMError("GEMINI_API_KEY is not set. Use --provider recorded to replay saved real responses.")
        body = json.dumps({"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                           "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "maxOutputTokens": 4096}}).encode()
        for attempt in range(10):
            with self.pace:      # one shared pace, whatever the number of threads
                now = time.time(); start = max(now, self.next); self.next = start + self.min_interval
            time.sleep(start - now)
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent", body,
                                         {"Content-Type": "application/json", "x-goog-api-key": key})
            try:
                with urllib.request.urlopen(req, timeout=180) as r: j = json.load(r)
                parts = j.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                if text: return text, j.get("modelVersion", self.model)
            except urllib.error.HTTPError as e:
                if e.code == 429 and "PerDay" in e.read().decode(errors="replace"): raise LLMError("Daily free-tier quota reached; rerun later, saved responses are kept.") from None
                if e.code not in (429, 500, 502, 503, 504): raise LLMError(f"Gemini HTTP {e.code}") from None
            except (TimeoutError, OSError): pass
            time.sleep(min(60, 3 * 2 ** attempt))
        raise LLMError("Gemini did not answer after 10 attempts")

class Local(LLM):
    provider = "local"
    def __init__(self, path=None, record=None, threads=2):
        super().__init__(record); self.path = path or os.environ.get("LOCAL_GGUF", ""); self.model = pathlib.Path(self.path).stem; self.threads = threads; self.engine = None
    def _call(self, prompt):
        if self.engine is None:
            from llama_cpp import Llama
            self.engine = Llama(self.path, n_ctx=8192, n_threads=self.threads, verbose=False)
        r = self.engine.create_chat_completion([{"role": "user", "content": prompt}], temperature=0, max_tokens=700, response_format={"type": "json_object"})
        return r["choices"][0]["message"]["content"], self.model

class Recorded(LLM):
    provider = "recorded"
    def __init__(self, model="gemini-3.1-flash-lite", record=None): super().__init__(record); self.model = model
    def _call(self, prompt): raise LLMError("No recorded response for this prompt. Recorded mode only replays earlier real runs; use --provider gemini for new input.")

def make(provider, model=None, record=None):
    if provider == "local": return Local(model, record)
    return {"gemini": Gemini, "recorded": Recorded}[provider](model or "gemini-3.1-flash-lite", record)
