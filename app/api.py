"""Incident response API.

POST /webhook/alertmanager  Prometheus Alertmanager webhook (Bearer WEBHOOK_TOKEN)
GET  /incidents             list / filter
POST /incidents/{id}/approve/{action}   human approval for risky actions
POST /incidents/{id}/postmortem         LLM-drafted blameless postmortem from the timeline
"""
from __future__ import annotations

import hmac
import os
from functools import lru_cache
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException

from aicommon import AuditLogger, get_chat_model, get_settings

from .db import IncidentStore
from .integrations import execute_action, fetch_logs, notify
from .triage import RunbookIndex, build_triage

app = FastAPI(title="Incident Response Copilot")
HERE = Path(__file__).parent.parent


@lru_cache
def deps():
    llm = get_chat_model()
    graph = build_triage(llm, RunbookIndex(HERE / "runbooks"), fetch_logs, execute_action, notify)
    return llm, graph, IncidentStore(), AuditLogger(get_settings().audit_log_path)


def check_token(authorization: str = Header(default="")):
    expected = f"Bearer {os.getenv('WEBHOOK_TOKEN', '')}"
    if not os.getenv("WEBHOOK_TOKEN") or not hmac.compare_digest(authorization, expected):
        raise HTTPException(401, "bad token")


def operator(x_operator: str = Header(default="")) -> str:
    if not x_operator:
        raise HTTPException(401, "X-Operator header required")   # put SSO/OIDC proxy in front in prod
    return x_operator


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/webhook/alertmanager", dependencies=[Depends(check_token)])
def alertmanager(payload: dict):
    llm, graph, store, audit = deps()
    created = []
    for alert in payload.get("alerts", []):
        if alert.get("status") == "resolved":
            continue
        s = graph.invoke({"alert": alert})
        iid = store.create(source="alertmanager", title=s["title"], severity=s["severity"],
                           category=s["category"], summary=s["summary"], runbook=s["runbook_name"],
                           actions=s["actions"], raw=alert, status=s["status"])
        store.add_event(iid, f"triaged as {s['severity']} ({s['category']}); runbook {s['runbook_name']}")
        for a in s["actions"]:
            store.add_event(iid, f"action {a['name']}: {a['status']}")
        audit.log("triage-agent", "triage", iid, s["status"], {"actions": s["actions"]})
        created.append({"id": iid, "severity": s["severity"], "status": s["status"]})
    return {"incidents": created}


@app.get("/incidents")
def list_incidents(status: str | None = None):
    return deps()[2].list(status)


@app.post("/incidents/{iid}/approve/{action}")
def approve(iid: str, action: str, who: str = Depends(operator)):
    _, _, store, audit = deps()
    inc = store.get(iid) or {}
    acts = inc.get("actions") or []
    match = [a for a in acts if a["name"] == action and a["status"] == "awaiting_approval"]
    if not match:
        raise HTTPException(404, "no such pending action")
    result = execute_action(action, inc["raw"])
    acts = [{**a, "status": "done", "result": result, "approved_by": who} if a is match[0] else a for a in acts]
    status = "mitigated" if all(a["status"] in ("done", "rejected_not_allowlisted") for a in acts) else inc["status"]
    store.update(iid, actions=acts, status=status)
    store.add_event(iid, f"{who} approved {action}: {result}")
    audit.log(who, "approve_action", iid, "approved", {"action": action, "result": result})
    return store.get(iid)


@app.post("/incidents/{iid}/resolve")
def resolve(iid: str, who: str = Depends(operator)):
    store = deps()[2]
    store.update(iid, status="resolved")
    store.add_event(iid, f"resolved by {who}")
    return store.get(iid)


@app.post("/incidents/{iid}/postmortem")
def postmortem(iid: str):
    llm, _, store, _ = deps()
    inc = store.get(iid)
    if not inc:
        raise HTTPException(404)
    draft = llm.invoke(
        "Write a blameless postmortem in markdown with: Summary, Impact, Timeline, Root cause (hypothesis), "
        f"What went well, Action items with owners.\nIncident: {inc['title']} ({inc['severity']})\n"
        f"Summary: {inc['summary']}\nTimeline: {inc['timeline']}\nActions: {inc['actions']}").content
    return {"id": iid, "postmortem": draft}
