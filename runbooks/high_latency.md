# Runbook: API latency high

Symptoms: p95 latency above SLO, timeouts from upstream callers, queue backlog growing.
1. Check recent deploys; if a deploy happened in the last hour, roll back (action: rollback_deploy, needs approval).
2. Check downstream dependencies (database, cache, third-party APIs) for errors.
3. Safe action: scale out the service by one replica (action: scale_out).
Owner: owning service team. Severity guide: P2 if customer-facing SLO burns faster than 10x.
