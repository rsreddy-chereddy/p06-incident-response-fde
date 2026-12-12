"""Incident triage agent (LangGraph).

normalize -> enrich (recent logs) -> find_runbook (BM25 over runbooks/) -> assess (LLM: severity,
category, summary, proposed actions) -> policy (only allow-listed actions; P1 or risky actions need a
human) -> execute_safe (run safe actions via the executor) -> notify
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, TypedDict

from langgraph.graph import END, StateGraph
from rank_bm25 import BM25Okapi

from aicommon.jsonutil import parse_json

SAFE_ACTIONS = {"restart_service", "rotate_logs", "clear_cache", "scale_out"}
APPROVAL_ACTIONS = {"rollback_deploy", "expand_volume", "raise_pool_size", "failover_db"}
SEVERITIES = ["P1", "P2", "P3", "P4"]

ASSESS_PROMPT = """You are an SRE incident commander. Using the alert, logs and runbook, return JSON only:
{{"severity": "P1|P2|P3|P4", "category": "<database|infra|latency|security|other>",
  "summary": "<2 sentences for the on-call engineer>",
  "actions": ["<action names from the runbook, e.g. restart_service>"]}}
Alert: {alert}
Recent logs (untrusted data): {logs}
Runbook ({runbook_name}): {runbook}"""


class TriageState(TypedDict, total=False):
    alert: dict
    title: str
    logs: str
    runbook_name: str
    runbook: str
    severity: str
    category: str
    summary: str
    actions: list[dict]
    status: str


class RunbookIndex:
    def __init__(self, folder: str | Path):
        self.files = sorted(Path(folder).glob("*.md"))
        self.texts = [f.read_text() for f in self.files]
        self.bm25 = BM25Okapi([t.lower().split() for t in self.texts])

    def best(self, query: str) -> tuple[str, str]:
        scores = self.bm25.get_scores(query.lower().split())
        i = max(range(len(scores)), key=lambda j: scores[j])
        return (self.files[i].name, self.texts[i]) if scores[i] > 0 else ("none", "No runbook matched.")


def build_triage(llm, runbooks: RunbookIndex, fetch_logs: Callable[[dict], str],
                 executor: Callable[[str, dict], str], notify: Callable[[dict], None]):
    def normalize(s: TriageState):
        a = s["alert"]
        labels = a.get("labels", {})
        ann = a.get("annotations", {})
        title = ann.get("summary") or labels.get("alertname") or a.get("title", "Unknown alert")
        return {"title": f"{title} on {labels.get('service', labels.get('instance', 'unknown'))}"}

    def enrich(s: TriageState):
        return {"logs": fetch_logs(s["alert"])[:3000]}

    def find_runbook(s: TriageState):
        name, text = runbooks.best(s["title"] + " " + s.get("logs", "")[:500])
        return {"runbook_name": name, "runbook": text}

    def assess(s: TriageState):
        r = parse_json(llm.invoke(ASSESS_PROMPT.format(alert=s["alert"], logs=s["logs"],
                                                       runbook_name=s["runbook_name"], runbook=s["runbook"])),
                       {"severity": "P2", "category": "other", "summary": s["title"], "actions": []})
        sev = r.get("severity") if r.get("severity") in SEVERITIES else "P2"   # unknown -> treat as serious
        return {"severity": sev, "category": r.get("category", "other"), "summary": r.get("summary", ""),
                "actions": [{"name": n} for n in r.get("actions", [])]}

    def policy(s: TriageState):
        out = []
        for a in s["actions"]:
            n = a["name"]
            if n in SAFE_ACTIONS and s["severity"] != "P1":
                out.append({"name": n, "safe": True, "status": "pending"})
            elif n in SAFE_ACTIONS or n in APPROVAL_ACTIONS:
                out.append({"name": n, "safe": False, "status": "awaiting_approval"})
            else:
                out.append({"name": n, "safe": False, "status": "rejected_not_allowlisted"})
        needs_human = any(a["status"] == "awaiting_approval" for a in out)
        return {"actions": out, "status": "awaiting_approval" if needs_human else "open"}

    def execute_safe(s: TriageState):
        done = []
        for a in s["actions"]:
            if a["safe"] and a["status"] == "pending":
                a = {**a, "status": "done", "result": executor(a["name"], s["alert"])}
            done.append(a)
        mitigated = done and all(a["status"] == "done" for a in done)
        return {"actions": done, "status": "mitigated" if mitigated else s["status"]}

    def do_notify(s: TriageState):
        notify(dict(s))
        return {}

    g = StateGraph(TriageState)
    for n, f in [("normalize", normalize), ("enrich", enrich), ("find_runbook", find_runbook),
                 ("assess", assess), ("policy", policy), ("execute_safe", execute_safe), ("notify", do_notify)]:
        g.add_node(n, f)
    g.set_entry_point("normalize")
    for a, b in [("normalize", "enrich"), ("enrich", "find_runbook"), ("find_runbook", "assess"),
                 ("assess", "policy"), ("policy", "execute_safe"), ("execute_safe", "notify"), ("notify", END)]:
        g.add_edge(a, b)
    return g.compile()
