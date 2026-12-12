# Runbook: database connection pool exhausted

Symptoms: errors like "too many connections", "connection pool timeout", API latency spikes, 5xx errors.
1. Check active connections: SELECT count(*) FROM pg_stat_activity;
2. Identify long-running queries and terminate idle-in-transaction sessions older than 10 minutes.
3. Safe action: restart the API pods/containers one at a time (action: restart_service).
4. If connections stay high, scale API replicas down and raise the pool size only after DBA approval.
Owner: payments-platform team. Severity guide: P1 if payments API error rate above 5 percent.
