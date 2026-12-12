# Runbook: disk usage high on a node

Symptoms: disk usage above 90 percent, "No space left on device", log shipping failures.
1. Find large directories: du -xh / | sort -h | tail -20
2. Safe action: rotate and compress logs (action: rotate_logs), clear the package cache (action: clear_cache).
3. If a data volume is full, expand the volume (needs approval) and investigate unexpected growth.
Owner: infra team. Severity guide: P2 if above 95 percent on a database node, otherwise P3.
