# P06 · Enterprise Incident Response (FDE project) on DigitalOcean

Business problem: on-call engineers lose the first 20–30 minutes of every incident gathering logs and
finding the runbook. The copilot receives Alertmanager webhooks, enriches with Loki logs, finds the
right runbook (BM25), has the LLM assess severity/category/summary/actions, enforces an action
allow-list (safe actions auto-run except on P1; risky ones wait for a human), notifies Slack, keeps
an incident timeline in Postgres, and drafts blameless postmortems.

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

---
Part of a set of 13 GenAI end-to-end projects, written from Krish Naik Academy course outlines.
`libs/aicommon/` is the shared library (settings, LLM factory with `LLM_PROVIDER` = openai, vertex,
databricks or litellm, guardrails, hash-chained audit log, chunking, Qdrant helpers).

Run the offline tests (fake LLMs, in-memory stores): `make install && make test`
