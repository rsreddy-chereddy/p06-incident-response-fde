# P06 · Enterprise Incident Response (FDE project) on DigitalOcean

> An incident-response copilot for on-call engineers: it triages Alertmanager alerts, finds the runbook, runs safe actions and drafts the postmortem. Runs on DigitalOcean.

![Python](https://img.shields.io/badge/python-3.11-blue)
![Tests](https://img.shields.io/badge/tests-offline%20%E2%9C%93-brightgreen)
![Status](https://img.shields.io/badge/status-portfolio%20project-informational)

## Overview

On-call engineers lose the first 20–30 minutes of every incident gathering logs and finding the right runbook. The copilot receives Alertmanager webhooks, enriches them with Loki logs, finds the matching runbook with BM25, and has the LLM assess severity, category, summary and next actions. An action allow-list decides what can run automatically (never on P1) and what waits for a human. It notifies Slack, keeps a timeline in Postgres and drafts a blameless postmortem.

## Architecture

```mermaid
flowchart LR
    AM["Alertmanager webhook"] --> EN["Enrich<br/>Loki logs"] --> RB["Find runbook<br/>BM25"] --> TR["LLM triage<br/>severity, summary, actions"]
    TR --> AL{"Action allow-list"}
    AL -- "safe, not P1" --> EX["Auto-run<br/>dry-run by default"]
    AL -- risky --> HU["Human approval"] --> EX
    TR --> SL["Slack"]
    EX & TR --> DB[("Postgres timeline")] --> PM["Blameless postmortem"]
```

## Highlights

- Alert triage with log enrichment from Loki and runbook retrieval with BM25
- Action allow-list: safe actions auto-run except on P1, risky ones need operator approval
- Dry-run executor by default (EXECUTE=1 to wire real actions)
- Incident timeline in Postgres, Slack notifications and LLM-drafted postmortems
- Deploys to DigitalOcean App Platform with managed Postgres, or a Droplet with Caddy HTTPS

## Tech stack

| Area | Tools |
|---|---|
| Triage | LangGraph, OpenAI, rank-bm25 |
| Integrations | Alertmanager, Loki, Slack |
| Data | PostgreSQL (SQLAlchemy), SQLite locally |
| Serving | FastAPI |
| Cloud | DigitalOcean App Platform, Droplet + Caddy |

## Repository layout

| Path | Purpose |
|---|---|
| `app/triage.py` | Enrichment, runbook search, LLM triage and action policy |
| `app/integrations.py` | Loki, Slack and action executor |
| `app/db.py` | Incident and timeline storage |
| `app/api.py` | Webhook, incidents, approvals and postmortem endpoints |
| `runbooks/` | Sample runbooks |
| `.do/app.yaml`, `deploy/` | App Platform spec, Droplet compose, Alertmanager config |
| `libs/aicommon/` | Shared library (see below) |
| `tests/` | Offline tests |

## Quick start

Requires Python 3.11+. Copy `.env.example` to `.env` and fill in the provider keys you use.

```bash
pip install -e libs/aicommon[openai] && pip install -r requirements.txt
cp .env.example .env && uvicorn app.api:app --port 8080
curl -X POST localhost:8080/webhook/alertmanager -H "Authorization: Bearer change-me" \
  -H 'Content-Type: application/json' -d @sample_alert.json
curl localhost:8080/incidents
curl -X POST localhost:8080/incidents/INC-XXXX/approve/restart_service -H 'X-Operator: raja'
curl -X POST localhost:8080/incidents/INC-XXXX/postmortem
PYTHONPATH=. pytest -q tests
# Deploy: App Platform + managed Postgres
doctl apps create --spec .do/app.yaml   # then set secrets in the console
# or a Droplet: see deploy/docker-compose.droplet.yml (Caddy HTTPS)
# Clean up: doctl apps delete <app-id>; doctl databases delete <db-id>
```

`EXECUTE=1` switches the executor from dry-run to real actions (wire `execute_action` to your tooling).

## Tests

The test suite runs fully offline with fake LLMs and in-memory stores, so no API keys or cloud resources are needed.

```bash
make install && make test
```

## Shared library

`libs/aicommon/` is a small shared package used across the series: typed settings, an LLM factory (`LLM_PROVIDER` = `openai`, `vertex`, `databricks` or `litellm`), guardrails, a hash-chained audit log, chunking helpers and Qdrant utilities.

## About

Part of a 13-project series of end-to-end GenAI systems built by [@rsreddy-chereddy](https://github.com/rsreddy-chereddy), following Krish Naik Academy course outlines. All sample data is synthetic.
