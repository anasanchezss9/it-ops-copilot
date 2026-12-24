# Runbook: Long-Running Database Lock

**ID**: RB-DB-001
**Severity**: P2 - High
**Affected applications**: any application using Aurora / SQL Server / Postgres
**Target MTTR**: 20 minutes
**Owner**: DBA

## Symptoms

- Queries taking much longer than usual
- Growing queue of active connections
- Higher latency in the applications that use the database
- `cpu_high` or `latency_high` alerts on the database server
- Tickets in the `Database` category in the P2/P3 queue

## Diagnosis - Aurora MySQL

```sql
SHOW PROCESSLIST;
SELECT * FROM information_schema.innodb_trx ORDER BY trx_started ASC;
SELECT * FROM performance_schema.metadata_locks WHERE owner_thread_id IS NOT NULL;
```

## Diagnosis - PostgreSQL

```sql
SELECT pid, usename, query_start, state, wait_event_type, wait_event, query
FROM pg_stat_activity
WHERE state != 'idle'
ORDER BY query_start;

SELECT * FROM pg_locks WHERE granted = false;
```

## Diagnosis - SQL Server

```sql
SELECT * FROM sys.dm_exec_requests WHERE blocking_session_id <> 0;
EXEC sp_who2;
```

## Mitigation

### Action 1: Identify the blocking transaction

Use the queries above to find the `pid` or `session_id` of the process holding the lock.

### Action 2: Confirm with the service owner

Before killing the transaction, confirm that no critical batch job is running.

### Action 3: Kill the session

- Aurora MySQL: `KILL <thread_id>;`
- PostgreSQL: `SELECT pg_terminate_backend(<pid>);`
- SQL Server: `KILL <session_id>;`

### Action 4: Investigate the query / application

After the database is released:
1. Capture the problematic query
2. Check the execution plan
3. Open a ticket with the owning squad
4. Consider adding an index or refactoring the query

## Prevention

- Enable the slow query log and alert on queries above 5 seconds
- Use timeouts at the application level
- Do focused code reviews on long transactions
- Consider READ COMMITTED isolation where appropriate
- Configure lock timeouts on the database

## When not to kill the session

- If the session is a planned maintenance job (VACUUM, ANALYZE, REINDEX)
- If a restore or backup is in progress
- Always validate with the owning team first
