"""Connectors to the client's systems. Each has a safe local default so the system runs end to end."""
from __future__ import annotations

import os
import time

import httpx


def fetch_logs(alert: dict) -> str:
    """Pull the last 15 minutes of logs for the alerting service from Grafana Loki, if configured."""
    url = os.getenv("LOKI_URL")
    service = alert.get("labels", {}).get("service", "")
    if not url or not service:
        return alert.get("annotations", {}).get("description", "no logs available")
    end = int(time.time() * 1e9)
    r = httpx.get(f"{url}/loki/api/v1/query_range", timeout=15, params={
        "query": f'{{service="{service}"}} |~ "(?i)error|timeout|exception"',
        "start": end - 15 * 60 * 10**9, "end": end, "limit": 50})
    r.raise_for_status()
    lines = [v[1] for stream in r.json()["data"]["result"] for v in stream["values"]]
    return "\n".join(lines[-50:])


def execute_action(name: str, alert: dict) -> str:
    """Executor for allow-listed actions. Replace the bodies with calls to your orchestrator
    (DigitalOcean API, Kubernetes, Ansible AWX...). Kept as dry-run unless EXECUTE=1."""
    service = alert.get("labels", {}).get("service", "unknown")
    if os.getenv("EXECUTE") != "1":
        return f"dry-run: would {name} for {service}"
    if name == "restart_service" and os.getenv("DO_APP_ID"):
        r = httpx.post(f"https://api.digitalocean.com/v2/apps/{os.environ['DO_APP_ID']}/deployments",
                       headers={"Authorization": f"Bearer {os.environ['DO_TOKEN']}"},
                       json={"force_build": False}, timeout=30)
        r.raise_for_status()
        return f"redeploy started: {r.json()['deployment']['id']}"
    return f"{name} not wired to a real executor yet"


def notify(state: dict) -> None:
    url = os.getenv("SLACK_WEBHOOK_URL")
    if not url:
        return
    acts = ", ".join(f"{a['name']}={a['status']}" for a in state.get("actions", [])) or "none"
    httpx.post(url, timeout=10, json={"text": f"*[{state.get('severity')}] {state.get('title')}*\n"
                                              f"{state.get('summary')}\nRunbook: {state.get('runbook_name')}\n"
                                              f"Actions: {acts}\nStatus: {state.get('status')}"})
