"""Data access layer for the dashboard.

Uses the SQL Warehouse via databricks-sql-connector with auth via Config().
Simple in-memory cache (TTL) so the warehouse is not hammered during the demo.
"""
from __future__ import annotations

import os
import time
import threading
from functools import wraps
from typing import Optional

import pandas as pd
from databricks import sql
from databricks.sdk.core import Config


CATALOG = os.getenv("CATALOG", "demo_catalog")
SCHEMA = os.getenv("SCHEMA", "infra_ti")
WAREHOUSE_ID = os.getenv("DATABRICKS_WAREHOUSE_ID")

# Local fallback for development outside Databricks Apps
_PROFILE = os.getenv("DATABRICKS_CONFIG_PROFILE", "DEFAULT")

_cache: dict[str, tuple[float, pd.DataFrame]] = {}
_cache_lock = threading.Lock()


def _config() -> Config:
    if "DATABRICKS_HOST" in os.environ or "DATABRICKS_CLIENT_ID" in os.environ:
        return Config()
    return Config(profile=_PROFILE)


def _connect():
    cfg = _config()
    if not WAREHOUSE_ID:
        raise RuntimeError("DATABRICKS_WAREHOUSE_ID is not set")
    return sql.connect(
        server_hostname=cfg.host.replace("https://", "").rstrip("/"),
        http_path=f"/sql/1.0/warehouses/{WAREHOUSE_ID}",
        credentials_provider=lambda: cfg.authenticate,
    )


def cached(ttl: int = 60):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            key = f"{fn.__name__}:{args}:{sorted(kwargs.items())}"
            now = time.time()
            with _cache_lock:
                hit = _cache.get(key)
                if hit and now - hit[0] < ttl:
                    return hit[1].copy()
            result = fn(*args, **kwargs)
            with _cache_lock:
                _cache[key] = (now, result)
            return result.copy()
        return wrapper
    return decorator


def query(sql_text: str) -> pd.DataFrame:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql_text)
            cols = [d[0] for d in cur.description]
            data = cur.fetchall()
    return pd.DataFrame(data, columns=cols)


# ---------------------------------------------------------------------------
# Dashboard queries
# ---------------------------------------------------------------------------


@cached(ttl=120)
def kpis() -> dict:
    """KPIs de cabecalho."""
    sql_text = f"""
    WITH
      inc_30 AS (
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN priority = 'P1' THEN 1 ELSE 0 END) AS p1,
               AVG(CASE WHEN status = 'resolved' THEN resolution_hours END) AS mttr
        FROM {CATALOG}.{SCHEMA}.incidents
        WHERE incident_date >= current_date() - INTERVAL 30 DAYS
      ),
      alerts_active AS (
        SELECT COUNT(*) AS active_alerts
        FROM {CATALOG}.{SCHEMA}.alerts
        WHERE status = 'active'
      ),
      cost_30 AS (
        SELECT SUM(cost_brl) AS cost_30d
        FROM {CATALOG}.{SCHEMA}.cloud_costs
        WHERE cost_date >= current_date() - INTERVAL 30 DAYS
      ),
      sla_breaches AS (
        SELECT COUNT(*) AS sla_breach_days
        FROM {CATALOG}.{SCHEMA}.sla_metrics
        WHERE metric_date >= current_date() - INTERVAL 30 DAYS
          AND sla_breach = true
      ),
      changes_30 AS (
        SELECT
          AVG(CASE WHEN outcome = 'successful' THEN 1.0 ELSE 0.0 END) * 100 AS success_rate
        FROM {CATALOG}.{SCHEMA}.change_requests
        WHERE scheduled_at >= current_date() - INTERVAL 30 DAYS
      ),
      servers_count AS (
        SELECT COUNT(*) AS n_servers FROM {CATALOG}.{SCHEMA}.servers
      )
    SELECT * FROM inc_30, alerts_active, cost_30, sla_breaches, changes_30, servers_count
    """
    df = query(sql_text)
    return df.iloc[0].to_dict()


@cached(ttl=120)
def incidents_by_day() -> pd.DataFrame:
    sql_text = f"""
    SELECT incident_date::date AS d,
           priority,
           COUNT(*) AS n
    FROM {CATALOG}.{SCHEMA}.incidents
    WHERE incident_date >= current_date() - INTERVAL 90 DAYS
    GROUP BY incident_date, priority
    ORDER BY d
    """
    return query(sql_text)


@cached(ttl=120)
def incidents_by_category() -> pd.DataFrame:
    sql_text = f"""
    SELECT category, priority, COUNT(*) AS n
    FROM {CATALOG}.{SCHEMA}.incidents
    WHERE incident_date >= current_date() - INTERVAL 30 DAYS
    GROUP BY category, priority
    ORDER BY category, priority
    """
    return query(sql_text)


@cached(ttl=120)
def top_apps_incidents(n: int = 10) -> pd.DataFrame:
    sql_text = f"""
    SELECT application,
           business_unit,
           COUNT(*) AS incidents_30d,
           SUM(CASE WHEN priority IN ('P1','P2') THEN 1 ELSE 0 END) AS p1_p2,
           ROUND(AVG(CASE WHEN status='resolved' THEN resolution_hours END), 2) AS mttr_h
    FROM {CATALOG}.{SCHEMA}.incidents
    WHERE incident_date >= current_date() - INTERVAL 30 DAYS
    GROUP BY application, business_unit
    ORDER BY incidents_30d DESC
    LIMIT {n}
    """
    return query(sql_text)


@cached(ttl=120)
def cost_by_provider_day() -> pd.DataFrame:
    sql_text = f"""
    SELECT cost_date::date AS d, provider, SUM(cost_brl) AS cost_brl
    FROM {CATALOG}.{SCHEMA}.cloud_costs
    WHERE cost_date >= current_date() - INTERVAL 90 DAYS
    GROUP BY cost_date, provider
    ORDER BY d
    """
    return query(sql_text)


@cached(ttl=120)
def cost_by_bu_30d() -> pd.DataFrame:
    sql_text = f"""
    SELECT business_unit, SUM(cost_brl) AS cost_brl
    FROM {CATALOG}.{SCHEMA}.cloud_costs
    WHERE cost_date >= current_date() - INTERVAL 30 DAYS
    GROUP BY business_unit
    ORDER BY cost_brl DESC
    """
    return query(sql_text)


@cached(ttl=120)
def cost_top_services_30d(n: int = 10) -> pd.DataFrame:
    sql_text = f"""
    SELECT provider, service, SUM(cost_brl) AS cost_brl
    FROM {CATALOG}.{SCHEMA}.cloud_costs
    WHERE cost_date >= current_date() - INTERVAL 30 DAYS
    GROUP BY provider, service
    ORDER BY cost_brl DESC
    LIMIT {n}
    """
    return query(sql_text)


@cached(ttl=120)
def sla_overview() -> pd.DataFrame:
    sql_text = f"""
    SELECT service_name,
           ROUND(AVG(availability_pct), 4) AS avail_30d,
           MAX(sla_target_pct) AS target,
           SUM(CASE WHEN sla_breach THEN 1 ELSE 0 END) AS breach_days,
           ROUND(AVG(latency_p95_ms), 1) AS lat_p95,
           ROUND(AVG(error_rate_pct), 3) AS error_rate
    FROM {CATALOG}.{SCHEMA}.sla_metrics
    WHERE metric_date >= current_date() - INTERVAL 30 DAYS
    GROUP BY service_name
    ORDER BY breach_days DESC, avail_30d ASC
    """
    return query(sql_text)


@cached(ttl=120)
def sla_trend() -> pd.DataFrame:
    sql_text = f"""
    SELECT metric_date::date AS d, service_name, availability_pct, latency_p95_ms
    FROM {CATALOG}.{SCHEMA}.sla_metrics
    WHERE metric_date >= current_date() - INTERVAL 60 DAYS
      AND service_name IN ('ecommerce-web', 'ecommerce-api', 'checkout-service', 'payment-gateway')
    ORDER BY d
    """
    return query(sql_text)


@cached(ttl=120)
def alerts_active_by_app() -> pd.DataFrame:
    sql_text = f"""
    SELECT application,
           SUM(CASE WHEN severity='critical' THEN 1 ELSE 0 END) AS critical,
           SUM(CASE WHEN severity='warning' THEN 1 ELSE 0 END) AS warning,
           COUNT(*) AS total
    FROM {CATALOG}.{SCHEMA}.alerts
    WHERE status = 'active'
    GROUP BY application
    ORDER BY critical DESC, total DESC
    LIMIT 12
    """
    return query(sql_text)


@cached(ttl=120)
def changes_by_team() -> pd.DataFrame:
    sql_text = f"""
    SELECT owner_team,
           COUNT(*) AS total,
           SUM(CASE WHEN outcome='successful' THEN 1 ELSE 0 END) AS ok,
           SUM(CASE WHEN outcome='failed' THEN 1 ELSE 0 END) AS failed,
           SUM(CASE WHEN outcome='rolled_back' THEN 1 ELSE 0 END) AS rolled_back,
           ROUND(AVG(CASE WHEN outcome='successful' THEN 1.0 ELSE 0.0 END)*100, 1) AS success_pct
    FROM {CATALOG}.{SCHEMA}.change_requests
    WHERE scheduled_at >= current_date() - INTERVAL 90 DAYS
    GROUP BY owner_team
    ORDER BY total DESC
    """
    return query(sql_text)


@cached(ttl=120)
def server_inventory() -> pd.DataFrame:
    sql_text = f"""
    SELECT provider,
           environment,
           criticality,
           COUNT(*) AS n
    FROM {CATALOG}.{SCHEMA}.servers
    GROUP BY provider, environment, criticality
    ORDER BY provider, environment
    """
    return query(sql_text)
