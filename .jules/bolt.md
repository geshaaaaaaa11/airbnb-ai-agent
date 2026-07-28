# Bolt's Learning Journal

## 2025-07-27 - SQLite Query Performance Optimization
**Learning:** Found that queries to `listings` sorted by `created_at` and `agent_logs` sorted by `timestamp` were scanning tables and using temporary B-trees in SQLite, which can be extremely slow as database size grows.
**Action:** Created explicit database indexes on `listings(created_at)` and `agent_logs(timestamp)` inside database initialization logic (`init_db`) to avoid slow table scans and sorting steps.
