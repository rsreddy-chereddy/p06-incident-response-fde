from langchain_core.language_models import FakeListChatModel

from app.db import IncidentStore
from app.triage import RunbookIndex, build_triage

ALERT = {"status": "firing", "labels": {"alertname": "PostgresTooManyConnections", "service": "payments-api"},
         "annotations": {"summary": "too many connections connection pool timeout",
                         "description": "pool exhausted"}}


def _graph(resp, executed):
    return build_triage(FakeListChatModel(responses=[resp]), RunbookIndex("runbooks"),
                        lambda a: "ERROR connection pool timeout", lambda n, a: executed.append(n) or "ok",
                        lambda s: None)


def test_safe_action_auto_executed_for_p2():
    ran = []
    s = _graph('{"severity":"P2","category":"database","summary":"pool","actions":["restart_service"]}', ran) \
        .invoke({"alert": ALERT})
    assert s["runbook_name"] == "db_connection_pool.md"
    assert ran == ["restart_service"] and s["status"] == "mitigated"


def test_p1_needs_approval_and_unknown_action_rejected():
    ran = []
    s = _graph('{"severity":"P1","category":"database","summary":"x","actions":["restart_service","drop_table"]}',
               ran).invoke({"alert": ALERT})
    assert ran == [] and s["status"] == "awaiting_approval"
    assert {a["name"]: a["status"] for a in s["actions"]}["drop_table"] == "rejected_not_allowlisted"


def test_store_roundtrip(tmp_path):
    st = IncidentStore(f"sqlite:///{tmp_path}/i.db")
    iid = st.create(title="t", severity="P3", actions=[], raw={})
    st.add_event(iid, "hello")
    assert st.get(iid)["timeline"][0]["event"] == "hello"
