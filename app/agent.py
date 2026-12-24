"""
InfraOps Copilot - agent for the IT infrastructure team of the Ondolar demo.

Architecture:
  - Router LLM (Foundation Model) classifies the question:
      * GENIE    -> needs data / SQL (e.g. "how many P1 incidents this week?")
      * RUNBOOK  -> needs a procedure / documentation (e.g. "what to do when a store is offline?")
      * BOTH     -> runbook first, then Genie for numeric context
  - GENIE    -> Genie Conversation API
  - RUNBOOK  -> Knowledge Assistant endpoint via /serving-endpoints/<name>/invocations

Answers follow the language selected in the UI (lang="en" or lang="pt").
"""
from __future__ import annotations

import os
import time
import json
import logging
from dataclasses import dataclass, field
from typing import Optional

import requests
from databricks.sdk.core import Config


log = logging.getLogger("infraops_agent")
log.setLevel(logging.INFO)


GENIE_SPACE_ID    = os.getenv("GENIE_SPACE_ID", "")
KA_ENDPOINT       = os.getenv("KA_ENDPOINT", "")
ROUTER_ENDPOINT   = os.getenv("ROUTER_LLM_ENDPOINT", "databricks-claude-sonnet-4-5")
PROFILE           = os.getenv("DATABRICKS_CONFIG_PROFILE", "DEFAULT")


MESSAGES = {
    "en": {
        "no_genie": "GENIE_SPACE_ID is not configured.",
        "no_ka": "KA_ENDPOINT is not configured.",
        "genie_busy": "Genie is handling many questions right now. Wait a few seconds and try again.",
        "ka_busy": "The runbook assistant is handling many questions right now. Wait a few seconds and try again.",
        "rate_limit": "Upstream rate limit (we tried {n} times). Wait a few seconds and ask again.",
        "genie_status": "Genie returned status: {status} - {detail}",
        "genie_empty": "Genie returned an empty answer. Try rephrasing the question.",
        "genie_default": "Here is the result of the query.",
        "genie_http": "Genie HTTP error: {code} - {body}",
        "genie_error": "Error calling Genie: {err}",
        "ka_http": "KA HTTP error: {code} - {body}",
        "ka_error": "Error calling KA: {err}",
        "lang_hint": "Answer in English.",
    },
    "pt": {
        "no_genie": "GENIE_SPACE_ID nao configurado.",
        "no_ka": "KA_ENDPOINT nao configurado.",
        "genie_busy": "O Genie esta processando muitas perguntas no momento. Aguarde alguns segundos e tente novamente.",
        "ka_busy": "O assistente de runbooks esta processando muitas perguntas. Aguarde alguns segundos e tente novamente.",
        "rate_limit": "Rate limit no upstream (tentamos {n}x). Aguarde alguns segundos e pergunte novamente.",
        "genie_status": "Genie retornou status: {status} - {detail}",
        "genie_empty": "Genie retornou vazio. Reformule a pergunta.",
        "genie_default": "Aqui esta o resultado da consulta.",
        "genie_http": "Erro HTTP do Genie: {code} - {body}",
        "genie_error": "Erro chamando Genie: {err}",
        "ka_http": "Erro HTTP do KA: {code} - {body}",
        "ka_error": "Erro chamando KA: {err}",
        "lang_hint": "Responda em portugues brasileiro.",
    },
}


def _m(lang: str, key: str, **kw) -> str:
    table = MESSAGES.get(lang if lang in MESSAGES else "en", MESSAGES["en"])
    return table[key].format(**kw)


def _config() -> Config:
    if "DATABRICKS_HOST" in os.environ or "DATABRICKS_CLIENT_ID" in os.environ:
        return Config()
    return Config(profile=PROFILE)


def _headers(cfg: Config) -> dict:
    h = cfg.authenticate()
    h["Content-Type"] = "application/json"
    return h


def _host(cfg: Config) -> str:
    return cfg.host.rstrip("/")


# ---------------------------------------------------------------------------
# HTTP helper with retry/backoff for transient failures (429, 503).
#
# Foundation Model endpoints (Claude, KA) and the Genie API enforce per-second
# request limits. When they reply with 429 we MUST respect the Retry-After
# header instead of failing immediately; otherwise the user just sees a raw
# error bubble in the chat.
# ---------------------------------------------------------------------------


class RateLimitedError(Exception):
    """Raised when the upstream service is still rate-limited after our retries."""


def _request_with_retry(
    method: str,
    url: str,
    *,
    headers: dict,
    json_body: Optional[dict] = None,
    timeout: int = 60,
    max_attempts: int = 4,
    lang: str = "en",
) -> requests.Response:
    """POST/GET with exponential backoff on 429/503.

    Honors Retry-After header (capped at 30s so the UI does not feel frozen).
    Raises RateLimitedError if we exhaust attempts on 429.
    """
    last_err: Optional[Exception] = None
    backoff = 2.0
    for attempt in range(1, max_attempts + 1):
        try:
            if method == "POST":
                r = requests.post(url, headers=headers, json=json_body, timeout=timeout)
            else:
                r = requests.get(url, headers=headers, timeout=timeout)
        except requests.RequestException as e:
            last_err = e
            if attempt == max_attempts:
                raise
            time.sleep(backoff)
            backoff = min(backoff * 2, 8)
            continue

        if r.status_code in (429, 503):
            retry_after_raw = r.headers.get("Retry-After", "")
            try:
                retry_after = float(retry_after_raw) if retry_after_raw else backoff
            except ValueError:
                retry_after = backoff
            retry_after = min(retry_after, 30.0)
            log.warning(
                "upstream %s on %s (attempt %d/%d), waiting %.1fs",
                r.status_code, url.split("/api")[-1], attempt, max_attempts, retry_after,
            )
            if attempt == max_attempts:
                if r.status_code == 429:
                    raise RateLimitedError(_m(lang, "rate_limit", n=max_attempts))
                r.raise_for_status()
            time.sleep(retry_after)
            backoff = min(backoff * 2, 8)
            continue

        return r

    # Should not reach here
    if last_err:
        raise last_err
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------------------
# Router via Foundation Model
# ---------------------------------------------------------------------------

ROUTER_SYSTEM = """You are an intent classifier for the IT infrastructure copilot of Ondolar, a retailer.

Classify the user's question into ONE of the categories:

- DATA: the question asks for metrics, counts, lists, comparisons or analysis of incidents,
  alerts, cloud costs, SLA, changes, servers. Keywords: "how many", "what is the", "total",
  "compare", "top", "average", "last X days", "MTTR", "cost", "availability". Portuguese
  equivalents apply too ("quantos", "qual o", "total", "compara", "top", "media", "custo").

- RUNBOOK: the question asks for a procedure, how to do something, policy, how to diagnose,
  what to do when something happens, process, best practices, architecture. Keywords: "how",
  "procedure", "step by step", "diagnose", "resolve", "policy", "standard", "architecture",
  "owner". Portuguese equivalents apply too ("como", "procedimento", "passo a passo", "politica").

- BOTH: the question combines both. Example: "how many database incidents and how do I handle a lock?"

Answer ONLY with JSON: {"route": "DATA"} or {"route": "RUNBOOK"} or {"route": "BOTH"}.
No explanation, no markdown, nothing but the JSON."""


def route_question(question: str, lang: str = "en") -> str:
    cfg = _config()
    url = f"{_host(cfg)}/serving-endpoints/{ROUTER_ENDPOINT}/invocations"
    body = {
        "messages": [
            {"role": "system", "content": ROUTER_SYSTEM},
            {"role": "user", "content": question},
        ],
        "temperature": 0,
        "max_tokens": 32,
    }
    try:
        r = _request_with_retry("POST", url, headers=_headers(cfg), json_body=body, timeout=30, lang=lang)
        r.raise_for_status()
        out = r.json()
        text = out["choices"][0]["message"]["content"].strip()
        text = text.strip("`").replace("json", "").strip()
        parsed = json.loads(text)
        route = parsed.get("route", "RUNBOOK").upper()
        if route not in ("DATA", "RUNBOOK", "BOTH"):
            return "RUNBOOK"
        return route
    except Exception as e:
        log.warning("route_question fallback (%s) -> RUNBOOK", e)
        return "RUNBOOK"


# ---------------------------------------------------------------------------
# Genie Conversation API
# ---------------------------------------------------------------------------


@dataclass
class GenieAnswer:
    text: str = ""
    sql: Optional[str] = None
    columns: list[str] = field(default_factory=list)
    rows: list[list] = field(default_factory=list)
    error: Optional[str] = None
    conversation_id: Optional[str] = None

    @property
    def has_table(self) -> bool:
        return bool(self.columns) and bool(self.rows)


def _wait_for_genie(cfg: Config, space_id: str, conversation_id: str, message_id: str,
                    timeout: int = 90, lang: str = "en") -> dict:
    start = time.time()
    url = f"{_host(cfg)}/api/2.0/genie/spaces/{space_id}/conversations/{conversation_id}/messages/{message_id}"
    last = {}
    while time.time() - start < timeout:
        r = _request_with_retry("GET", url, headers=_headers(cfg), timeout=20, lang=lang)
        r.raise_for_status()
        last = r.json()
        status = last.get("status")
        if status in ("COMPLETED", "FAILED", "CANCELLED"):
            return last
        time.sleep(2)
    last["status"] = "TIMEOUT"
    return last


def ask_genie(question: str, conversation_id: Optional[str] = None, lang: str = "en") -> GenieAnswer:
    if not GENIE_SPACE_ID:
        return GenieAnswer(error=_m(lang, "no_genie"))
    cfg = _config()
    try:
        if not conversation_id:
            url = f"{_host(cfg)}/api/2.0/genie/spaces/{GENIE_SPACE_ID}/start-conversation"
            r = _request_with_retry("POST", url, headers=_headers(cfg),
                                    json_body={"content": question}, timeout=60, lang=lang)
            r.raise_for_status()
            data = r.json()
            conversation_id = data["conversation_id"]
            message_id = data.get("message_id") or data["message"]["id"]
        else:
            url = f"{_host(cfg)}/api/2.0/genie/spaces/{GENIE_SPACE_ID}/conversations/{conversation_id}/messages"
            r = _request_with_retry("POST", url, headers=_headers(cfg),
                                    json_body={"content": question}, timeout=60, lang=lang)
            r.raise_for_status()
            data = r.json()
            message_id = data["message_id"]

        msg = _wait_for_genie(cfg, GENIE_SPACE_ID, conversation_id, message_id, lang=lang)
        if msg.get("status") != "COMPLETED":
            return GenieAnswer(
                error=_m(lang, "genie_status", status=msg.get("status"),
                         detail=msg.get("error", {}).get("error", "")),
                conversation_id=conversation_id,
            )

        ans = GenieAnswer(conversation_id=conversation_id)
        attachments = msg.get("attachments", []) or []

        # Explanatory text
        for att in attachments:
            if "text" in att:
                ans.text += (att["text"].get("content") or "") + "\n"

        # SQL and data
        for att in attachments:
            if "query" in att:
                qa = att["query"]
                ans.sql = qa.get("query")
                attach_id = att.get("attachment_id")
                if attach_id:
                    statement_response = _get_genie_query_result(
                        cfg, GENIE_SPACE_ID, conversation_id, message_id, attach_id, lang=lang
                    )
                    if statement_response:
                        manifest = statement_response.get("manifest", {})
                        result = statement_response.get("result", {}) or {}
                        cols = manifest.get("schema", {}).get("columns", [])
                        ans.columns = [c.get("name") for c in cols]
                        ans.rows = result.get("data_array", []) or []
                # Fallback text when there is no explanation
                if not ans.text.strip():
                    ans.text = qa.get("description", _m(lang, "genie_default"))

        if not ans.text.strip() and not ans.has_table:
            ans.text = _m(lang, "genie_empty")
        return ans
    except RateLimitedError as e:
        log.warning("Genie rate-limited: %s", e)
        return GenieAnswer(error=_m(lang, "genie_busy"))
    except requests.HTTPError as e:
        # Friendly message for the 429 case that comes through r.raise_for_status()
        sc = e.response.status_code if e.response is not None else None
        if sc == 429:
            return GenieAnswer(error=_m(lang, "genie_busy"))
        return GenieAnswer(error=_m(lang, "genie_http", code=sc,
                                    body=e.response.text[:300] if e.response is not None else ""))
    except Exception as e:
        return GenieAnswer(error=_m(lang, "genie_error", err=e))


def _get_genie_query_result(cfg, space_id, conversation_id, message_id, attachment_id,
                            lang: str = "en") -> Optional[dict]:
    """Returns the full statement_response (with manifest and result)."""
    url = (
        f"{_host(cfg)}/api/2.0/genie/spaces/{space_id}"
        f"/conversations/{conversation_id}/messages/{message_id}"
        f"/attachments/{attachment_id}/query-result"
    )
    try:
        r = _request_with_retry("GET", url, headers=_headers(cfg), timeout=60, lang=lang)
        if r.status_code == 200:
            return r.json().get("statement_response", {})
        return None
    except Exception as e:
        log.warning("query result error: %s", e)
        return None


# ---------------------------------------------------------------------------
# Knowledge Assistant via serving endpoint (chat completions)
# ---------------------------------------------------------------------------


@dataclass
class KAAnswer:
    text: str = ""
    citations: list[dict] = field(default_factory=list)
    error: Optional[str] = None


def ask_ka(question: str, history: Optional[list[dict]] = None, lang: str = "en") -> KAAnswer:
    if not KA_ENDPOINT:
        return KAAnswer(error=_m(lang, "no_ka"))
    cfg = _config()
    url = f"{_host(cfg)}/serving-endpoints/{KA_ENDPOINT}/invocations"

    # The language directive goes first so the assistant answers in the UI language.
    messages = [{"role": "system", "content": _m(lang, "lang_hint")}]
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": question})

    body = {"input": messages}
    try:
        r = _request_with_retry("POST", url, headers=_headers(cfg), json_body=body, timeout=90, lang=lang)
        r.raise_for_status()
        data = r.json()
    except RateLimitedError:
        return KAAnswer(error=_m(lang, "ka_busy"))
    except requests.HTTPError as e:
        sc = e.response.status_code if e.response is not None else None
        if sc == 429:
            return KAAnswer(error=_m(lang, "ka_busy"))
        return KAAnswer(error=_m(lang, "ka_http", code=sc,
                                 body=e.response.text[:400] if e.response is not None else ""))
    except Exception as e:
        return KAAnswer(error=_m(lang, "ka_error", err=e))

    ans = KAAnswer()
    # Try the supported response formats
    if "choices" in data and data["choices"]:
        ch = data["choices"][0]
        if "message" in ch:
            ans.text = ch["message"].get("content") or ""
        elif "text" in ch:
            ans.text = ch["text"] or ""
    elif "output" in data:
        out = data["output"]
        if isinstance(out, str):
            ans.text = out
        elif isinstance(out, list) and out:
            for item in out:
                if isinstance(item, dict):
                    if "content" in item:
                        c = item["content"]
                        if isinstance(c, list):
                            for sub in c:
                                if isinstance(sub, dict) and "text" in sub:
                                    ans.text += sub["text"]
                        elif isinstance(c, str):
                            ans.text += c
    elif "predictions" in data and data["predictions"]:
        p = data["predictions"][0]
        ans.text = p if isinstance(p, str) else json.dumps(p)
    else:
        ans.text = json.dumps(data)[:1500]

    # Citations - KA endpoints may return them in databricks_output
    raw_citations = data.get("citations") or (data.get("databricks_output") or {}).get("citations") or []
    if isinstance(raw_citations, list):
        ans.citations = raw_citations
    return ans


# ---------------------------------------------------------------------------
# Composition: route and answer
# ---------------------------------------------------------------------------


@dataclass
class CopilotResponse:
    route: str = ""
    ka: Optional[KAAnswer] = None
    genie: Optional[GenieAnswer] = None


def respond(question: str,
            ka_history: Optional[list[dict]] = None,
            genie_conversation_id: Optional[str] = None,
            lang: str = "en") -> CopilotResponse:
    route = route_question(question, lang=lang)
    resp = CopilotResponse(route=route)

    if route == "DATA":
        resp.genie = ask_genie(question, conversation_id=genie_conversation_id, lang=lang)
    elif route == "RUNBOOK":
        resp.ka = ask_ka(question, history=ka_history, lang=lang)
    else:  # BOTH
        resp.ka = ask_ka(question, history=ka_history, lang=lang)
        resp.genie = ask_genie(question, conversation_id=genie_conversation_id, lang=lang)
    return resp


if __name__ == "__main__":
    print("=== InfraOps Copilot - smoke test ===")
    test_qs = [
        "How many open P1 incidents in the last 30 days?",
        "What should we do when the e-commerce site is down?",
        "What are the cloud cost policies at Ondolar?",
    ]
    for q in test_qs:
        print(f"\n>>> {q}")
        r = respond(q, lang="en")
        print("ROUTE:", r.route)
        if r.ka:
            print("KA TEXT (200ch):", r.ka.text[:200])
        if r.genie:
            print("GENIE TEXT (200ch):", r.genie.text[:200])
            print("ROWS:", len(r.genie.rows))
