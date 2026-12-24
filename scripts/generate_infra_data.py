"""
Generate synthetic IT infrastructure data for Ondolar demo.

Tables produced (saved as Delta tables directly for fast Genie/dashboard use):
  - servers           : master inventory of servers, VMs and cloud resources
  - incidents         : IT incidents (P1-P4) with resolution, owner, RCA category
  - alerts            : monitoring alerts (CPU, memory, disk, latency)
  - cloud_costs       : daily cloud spend by provider/service/business_unit
  - sla_metrics       : daily SLA / availability metrics per service
  - change_requests   : ITIL changes (planned, emergency) and outcomes

Designed to feel like Ondolar: e-commerce + lojas físicas + DC's + multi-cloud (AWS, Azure, GCP).
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from faker import Faker

# =============================================================================
# CONFIGURATION
# =============================================================================
CATALOG = "demo_catalog"
SCHEMA = "infra_ti"

N_SERVERS = 450
N_INCIDENTS = 4500
N_ALERTS = 18000
N_CHANGES = 800

END_DATE = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
START_DATE = END_DATE - timedelta(days=180)

# Eventos especiais (realistas para Ondolar)
# 1) Black Friday - pico de tráfego e incidentes
BF_END = END_DATE - timedelta(days=15)
BF_START = BF_END - timedelta(days=4)
# 2) Incidente crítico no e-commerce - 7 dias atrás, durou 6h
INCIDENT_DATE = END_DATE - timedelta(days=7)
# 3) Migração cloud (custo aumenta gradualmente)
MIGRATION_START = END_DATE - timedelta(days=90)

SEED = 42

np.random.seed(SEED)
Faker.seed(SEED)
fake = Faker("pt_BR")

from pyspark.sql import SparkSession
spark = SparkSession.builder.getOrCreate()

# =============================================================================
# INFRA SETUP
# =============================================================================
print(f"[setup] Creating schema {CATALOG}.{SCHEMA}...")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.runbooks")

# =============================================================================
# 1) SERVERS / RESOURCES (master)
# =============================================================================
print("[1/6] Generating servers/resources...")

ENVIRONMENTS = ["production", "staging", "development", "dr"]
ENV_PROBS    = [0.55, 0.18, 0.20, 0.07]

PROVIDERS = ["AWS", "Azure", "GCP", "OnPrem-DC-SP", "OnPrem-DC-RJ"]
PROV_PROBS = [0.40, 0.25, 0.10, 0.18, 0.07]

OS_LIST = ["RHEL 9", "Ubuntu 22.04", "Windows Server 2022", "Windows Server 2019", "Amazon Linux 2", "RHEL 8"]
OS_PROBS = [0.25, 0.30, 0.15, 0.10, 0.15, 0.05]

# Aplicações típicas Ondolar
APPLICATIONS = [
    "ecommerce-web", "ecommerce-api", "checkout-service", "payment-gateway",
    "catalog-service", "search-elastic", "inventory-svc", "order-service",
    "crm-salesforce-conn", "loja-pos-sync", "logistica-tms", "wms-armazem",
    "frete-calc", "cadastro-cliente", "credito-financeira", "antifraude",
    "marketplace-seller", "bi-datalake-conn", "rh-payroll", "erp-sap",
    "rede-loja-vpn", "monitor-collector", "backup-service", "ad-domain-controller",
]
BU_LIST = ["E-commerce", "Lojas Fisicas", "Logistica", "Financeira", "Backoffice", "Plataforma", "Seguranca"]
BU_PROBS = [0.30, 0.25, 0.15, 0.10, 0.10, 0.07, 0.03]

REGIONS = ["sa-east-1", "brazilsouth", "southamerica-east1", "datacenter-sp", "datacenter-rj"]

INSTANCE_TYPES_CLOUD = ["m5.large", "m5.xlarge", "m5.2xlarge", "c5.large", "c5.2xlarge", "r5.xlarge", "r5.2xlarge", "t3.large"]
INSTANCE_TYPES_ONPREM = ["dell-r740", "dell-r750", "hpe-dl380", "vm-vmware-medium", "vm-vmware-large"]

servers = []
for i in range(N_SERVERS):
    env = np.random.choice(ENVIRONMENTS, p=ENV_PROBS)
    provider = np.random.choice(PROVIDERS, p=PROV_PROBS)
    bu = np.random.choice(BU_LIST, p=BU_PROBS)
    app = np.random.choice(APPLICATIONS)

    if provider in ("AWS", "Azure", "GCP"):
        region = "sa-east-1" if provider == "AWS" else ("brazilsouth" if provider == "Azure" else "southamerica-east1")
        instance_type = np.random.choice(INSTANCE_TYPES_CLOUD)
        is_cloud = True
    else:
        region = "datacenter-sp" if "SP" in provider else "datacenter-rj"
        instance_type = np.random.choice(INSTANCE_TYPES_ONPREM)
        is_cloud = False

    # CPU/RAM correlate with instance type
    cpu_lookup = {"m5.large": 2, "m5.xlarge": 4, "m5.2xlarge": 8, "c5.large": 2, "c5.2xlarge": 8,
                  "r5.xlarge": 4, "r5.2xlarge": 8, "t3.large": 2,
                  "dell-r740": 32, "dell-r750": 48, "hpe-dl380": 32,
                  "vm-vmware-medium": 4, "vm-vmware-large": 8}
    ram_lookup = {"m5.large": 8, "m5.xlarge": 16, "m5.2xlarge": 32, "c5.large": 4, "c5.2xlarge": 16,
                  "r5.xlarge": 32, "r5.2xlarge": 64, "t3.large": 8,
                  "dell-r740": 256, "dell-r750": 384, "hpe-dl380": 256,
                  "vm-vmware-medium": 16, "vm-vmware-large": 32}

    servers.append({
        "server_id": f"SRV-{i:05d}",
        "hostname": f"{app.replace('-','')}-{env[:3]}-{i:04d}.ondolar.local",
        "application": app,
        "business_unit": bu,
        "environment": env,
        "provider": provider,
        "region": region,
        "is_cloud": is_cloud,
        "operating_system": np.random.choice(OS_LIST, p=OS_PROBS),
        "instance_type": instance_type,
        "cpu_cores": cpu_lookup.get(instance_type, 4),
        "ram_gb": ram_lookup.get(instance_type, 16),
        "storage_gb": int(np.random.choice([100, 250, 500, 1000, 2000], p=[0.30, 0.30, 0.20, 0.15, 0.05])),
        "owner_team": np.random.choice(
            ["SRE-Plataforma", "DBA", "Redes", "Seguranca-Info", "Squad-Checkout",
             "Squad-Catalog", "Squad-Pagamentos", "Infra-Lojas", "Cloud-Ops"],
            p=[0.18, 0.10, 0.08, 0.07, 0.12, 0.10, 0.10, 0.15, 0.10]
        ),
        "criticality": np.random.choice(["critical", "high", "medium", "low"], p=[0.20, 0.30, 0.35, 0.15]),
        "created_at": fake.date_between(start_date="-3y", end_date="-30d").isoformat(),
    })

servers_pdf = pd.DataFrame(servers)

# Lookups
server_ids = servers_pdf["server_id"].tolist()
crit_map = dict(zip(servers_pdf["server_id"], servers_pdf["criticality"]))
app_map = dict(zip(servers_pdf["server_id"], servers_pdf["application"]))
team_map = dict(zip(servers_pdf["server_id"], servers_pdf["owner_team"]))
bu_map = dict(zip(servers_pdf["server_id"], servers_pdf["business_unit"]))
prov_map = dict(zip(servers_pdf["server_id"], servers_pdf["provider"]))
env_map = dict(zip(servers_pdf["server_id"], servers_pdf["environment"]))

# Weight: critical/high gets more incidents and alerts
crit_weight = servers_pdf["criticality"].map({"critical": 4.0, "high": 2.0, "medium": 1.0, "low": 0.4})
server_weights = (crit_weight / crit_weight.sum()).tolist()

print(f"  -> {len(servers_pdf)} servers")

# =============================================================================
# 2) INCIDENTS
# =============================================================================
print("[2/6] Generating incidents...")

CATEGORIES = ["Network", "Database", "Application", "Storage", "Security", "Cloud-Capacity", "Identity-AD", "Backup", "Hardware"]
CAT_PROBS = [0.18, 0.16, 0.22, 0.10, 0.08, 0.10, 0.08, 0.04, 0.04]

ROOT_CAUSES_BY_CAT = {
    "Network":       ["Latencia entre DC e cloud", "Pacote perdido em link MPLS", "BGP flap", "Falha em firewall", "Saturacao de banda"],
    "Database":      ["Lock prolongado", "Crescimento descontrolado de tabela", "Query mal otimizada", "Replicacao quebrada", "Tablespace cheio"],
    "Application":   ["Memory leak em pod", "Deploy com bug", "Dependencia externa indisponivel", "Configuracao errada", "Throttling de API"],
    "Storage":       ["Volume EBS atingiu IOPS limite", "NFS share sem espaco", "Falha em SAN", "Snapshot corrompido"],
    "Security":      ["Tentativa de acesso suspeita", "Certificado SSL expirado", "WAF block legitimo", "Patch de seguranca pendente"],
    "Cloud-Capacity":["Quota de vCPU atingida na regiao", "Auto-scaling group esgotou maximo", "Reserved instance expirou", "Spot interrupcao"],
    "Identity-AD":   ["Replicacao AD falhou", "Domain Controller indisponivel", "MFA service down", "Account lockout massivo"],
    "Backup":        ["Job de backup falhou", "Janela de backup excedida", "Restore test falhou"],
    "Hardware":      ["Disco fisico falhou", "Memoria ECC com erros", "Power supply com falha", "Fan com defeito"],
}

incidents = []
def get_incident_volume(date):
    day_of_week = date.weekday()
    base = 25
    # Black Friday spike - 4x volume
    if BF_START <= date <= BF_END:
        base *= 4.0
    # Major incident day - extra noise
    if date.date() == INCIDENT_DATE.date():
        base *= 3.5
    # weekends quieter
    if day_of_week >= 5:
        base *= 0.55
    base *= np.random.normal(1.0, 0.20)
    return max(2, int(base))

inc_idx = 0
for day in pd.date_range(START_DATE, END_DATE):
    daily = get_incident_volume(day.to_pydatetime())
    is_bf = BF_START <= day.to_pydatetime() <= BF_END
    is_major = day.date() == INCIDENT_DATE.date()
    for _ in range(daily):
        if inc_idx >= N_INCIDENTS:
            break
        sid = np.random.choice(server_ids, p=server_weights)
        crit = crit_map[sid]

        # Priority correlates with server criticality
        if crit == "critical":
            priority = np.random.choice(["P1", "P2", "P3"], p=[0.30, 0.50, 0.20])
        elif crit == "high":
            priority = np.random.choice(["P1", "P2", "P3", "P4"], p=[0.10, 0.40, 0.40, 0.10])
        else:
            priority = np.random.choice(["P2", "P3", "P4"], p=[0.15, 0.55, 0.30])

        # Major incident day: heavily weighted to Application/Network P1
        if is_major:
            priority = np.random.choice(["P1", "P2"], p=[0.65, 0.35])
            category = np.random.choice(["Application", "Network", "Database"], p=[0.55, 0.30, 0.15])
        elif is_bf:
            # BF: more app/capacity issues
            category = np.random.choice(CATEGORIES, p=[0.15, 0.18, 0.30, 0.08, 0.05, 0.16, 0.04, 0.02, 0.02])
        else:
            category = np.random.choice(CATEGORIES, p=CAT_PROBS)

        rca = np.random.choice(ROOT_CAUSES_BY_CAT[category])

        # Resolution time correlates with priority
        res_scale = {"P1": 2.5, "P2": 8.0, "P3": 28.0, "P4": 60.0}
        resolution = np.random.exponential(scale=res_scale[priority])
        # Add MTTR penalty during BF (overloaded teams)
        if is_bf:
            resolution *= np.random.uniform(1.2, 1.6)
        if is_major and priority == "P1":
            resolution = np.random.uniform(4.0, 7.0)  # pinned around 6h for major

        status = np.random.choice(["resolved", "resolved", "resolved", "in_progress", "open"],
                                   p=[0.80, 0.05, 0.05, 0.07, 0.03]) if (END_DATE - day.to_pydatetime()).days > 2 else \
                  np.random.choice(["resolved", "in_progress", "open"], p=[0.55, 0.30, 0.15])

        opened_at = day + timedelta(hours=np.random.randint(0, 24), minutes=np.random.randint(0, 60))
        resolved_at = opened_at + timedelta(hours=resolution) if status == "resolved" else None

        # Customer impact
        env = env_map[sid]
        if env == "production" and priority in ("P1", "P2"):
            customer_impact = np.random.choice(["high", "medium", "low"], p=[0.50, 0.35, 0.15])
        elif env == "production":
            customer_impact = np.random.choice(["medium", "low", "none"], p=[0.30, 0.50, 0.20])
        else:
            customer_impact = np.random.choice(["low", "none"], p=[0.30, 0.70])

        incidents.append({
            "incident_id": f"INC-{inc_idx:06d}",
            "server_id": sid,
            "application": app_map[sid],
            "business_unit": bu_map[sid],
            "owner_team": team_map[sid],
            "category": category,
            "priority": priority,
            "status": status,
            "title": f"{category} issue on {app_map[sid]} - {rca[:40]}",
            "root_cause": rca,
            "resolution_hours": round(resolution, 2) if status == "resolved" else None,
            "customer_impact": customer_impact,
            "opened_at": opened_at.isoformat(),
            "resolved_at": resolved_at.isoformat() if resolved_at else None,
            "incident_date": day.strftime("%Y-%m-%d"),
        })
        inc_idx += 1
    if inc_idx >= N_INCIDENTS:
        break

incidents_pdf = pd.DataFrame(incidents)
print(f"  -> {len(incidents_pdf)} incidents")

# =============================================================================
# 3) ALERTS (monitoring)
# =============================================================================
print("[3/6] Generating alerts...")

ALERT_TYPES = ["cpu_high", "memory_high", "disk_full", "latency_high", "error_rate", "service_down", "ssl_expiring", "pod_oom"]
ALERT_PROBS = [0.22, 0.18, 0.15, 0.15, 0.12, 0.06, 0.04, 0.08]
SEVERITY_LEVELS = ["critical", "warning", "info"]

alerts = []
for i in range(N_ALERTS):
    sid = np.random.choice(server_ids, p=server_weights)
    crit = crit_map[sid]
    alert_type = np.random.choice(ALERT_TYPES, p=ALERT_PROBS)

    if crit == "critical":
        severity = np.random.choice(SEVERITY_LEVELS, p=[0.45, 0.45, 0.10])
    else:
        severity = np.random.choice(SEVERITY_LEVELS, p=[0.20, 0.50, 0.30])

    # threshold values per type
    if alert_type in ("cpu_high", "memory_high"):
        value = round(np.random.uniform(75, 99), 1)
        threshold = 80.0
        unit = "%"
    elif alert_type == "disk_full":
        value = round(np.random.uniform(80, 98), 1)
        threshold = 85.0
        unit = "%"
    elif alert_type == "latency_high":
        value = round(np.random.exponential(500) + 200, 0)
        threshold = 300.0
        unit = "ms"
    elif alert_type == "error_rate":
        value = round(np.random.uniform(2, 25), 2)
        threshold = 1.0
        unit = "%"
    elif alert_type == "service_down":
        value = 0.0
        threshold = 1.0
        unit = "up"
    elif alert_type == "ssl_expiring":
        value = float(np.random.randint(1, 30))
        threshold = 30.0
        unit = "days"
    else:
        value = round(np.random.uniform(1, 5), 0)
        threshold = 1.0
        unit = "events"

    # date - heavier in BF
    days_back = int(np.random.exponential(60))
    days_back = min(days_back, 180)
    base_dt = END_DATE - timedelta(days=days_back, hours=np.random.randint(0, 24))
    # BF concentration boost
    if np.random.random() < 0.18:
        base_dt = BF_START + timedelta(seconds=np.random.randint(0, int((BF_END - BF_START).total_seconds())))

    is_resolved = np.random.random() > 0.18
    resolved_dt = base_dt + timedelta(minutes=int(np.random.exponential(45))) if is_resolved else None

    alerts.append({
        "alert_id": f"ALT-{i:07d}",
        "server_id": sid,
        "application": app_map[sid],
        "alert_type": alert_type,
        "severity": severity,
        "metric_value": value,
        "threshold": threshold,
        "unit": unit,
        "status": "resolved" if is_resolved else "active",
        "triggered_at": base_dt.isoformat(),
        "resolved_at": resolved_dt.isoformat() if resolved_dt else None,
        "alert_date": base_dt.strftime("%Y-%m-%d"),
    })

alerts_pdf = pd.DataFrame(alerts)
print(f"  -> {len(alerts_pdf)} alerts")

# =============================================================================
# 4) CLOUD COSTS
# =============================================================================
print("[4/6] Generating cloud costs...")

CLOUD_SERVICES = {
    "AWS":   ["EC2", "RDS", "S3", "EKS", "Lambda", "CloudFront", "DynamoDB", "DataTransfer", "ELB"],
    "Azure": ["VirtualMachines", "AzureSQL", "BlobStorage", "AKS", "Functions", "FrontDoor", "CosmosDB", "Bandwidth"],
    "GCP":   ["ComputeEngine", "CloudSQL", "GCS", "GKE", "CloudFunctions", "BigQuery", "Networking"],
}

costs = []
cost_id = 0
for day in pd.date_range(START_DATE, END_DATE):
    days_since_migration = max(0, (day.to_pydatetime() - MIGRATION_START).days)
    growth = 1.0 + (days_since_migration / 90.0) * 0.45  # +45% over 90 days

    for provider in ["AWS", "Azure", "GCP"]:
        for service in CLOUD_SERVICES[provider]:
            for bu in BU_LIST:
                # base cost varies
                base = {
                    "AWS":   {"EC2": 280, "RDS": 180, "S3": 35, "EKS": 120, "Lambda": 8, "CloudFront": 45, "DynamoDB": 60, "DataTransfer": 90, "ELB": 25},
                    "Azure": {"VirtualMachines": 240, "AzureSQL": 160, "BlobStorage": 30, "AKS": 110, "Functions": 6, "FrontDoor": 40, "CosmosDB": 70, "Bandwidth": 80},
                    "GCP":   {"ComputeEngine": 100, "CloudSQL": 80, "GCS": 18, "GKE": 60, "CloudFunctions": 4, "BigQuery": 90, "Networking": 35},
                }[provider].get(service, 50)

                bu_factor = {"E-commerce": 2.5, "Logistica": 1.4, "Lojas Fisicas": 1.0, "Plataforma": 1.6,
                             "Financeira": 1.1, "Backoffice": 0.6, "Seguranca": 0.4}[bu]

                cost = base * bu_factor * growth * np.random.uniform(0.85, 1.15)

                # BF spike
                if BF_START <= day.to_pydatetime() <= BF_END and bu == "E-commerce":
                    cost *= np.random.uniform(2.2, 2.8)

                # weekend slight drop
                if day.weekday() >= 5:
                    cost *= 0.85

                costs.append({
                    "cost_id": f"COST-{cost_id:08d}",
                    "cost_date": day.strftime("%Y-%m-%d"),
                    "provider": provider,
                    "service": service,
                    "business_unit": bu,
                    "cost_brl": round(cost, 2),
                })
                cost_id += 1

costs_pdf = pd.DataFrame(costs)
print(f"  -> {len(costs_pdf)} cost rows")

# =============================================================================
# 5) SLA METRICS
# =============================================================================
print("[5/6] Generating SLA metrics...")

KEY_SERVICES = [
    ("ecommerce-web", 99.95),
    ("ecommerce-api", 99.95),
    ("checkout-service", 99.99),
    ("payment-gateway", 99.99),
    ("catalog-service", 99.90),
    ("search-elastic", 99.50),
    ("order-service", 99.95),
    ("logistica-tms", 99.50),
    ("wms-armazem", 99.50),
    ("erp-sap", 99.90),
    ("crm-salesforce-conn", 99.50),
    ("antifraude", 99.95),
    ("loja-pos-sync", 99.50),
    ("rede-loja-vpn", 99.50),
]

sla_rows = []
for day in pd.date_range(START_DATE, END_DATE):
    is_bf = BF_START <= day.to_pydatetime() <= BF_END
    is_major = day.date() == INCIDENT_DATE.date()
    for service_name, sla_target in KEY_SERVICES:
        # base availability above target
        avail = sla_target + np.random.uniform(0.001, 0.04)
        avail = min(100.0, avail)

        # BF: degrade slightly
        if is_bf and service_name in ("ecommerce-web", "ecommerce-api", "checkout-service", "search-elastic"):
            avail -= np.random.uniform(0.05, 0.50)
        # Major incident
        if is_major and service_name in ("ecommerce-web", "ecommerce-api", "checkout-service"):
            avail -= np.random.uniform(2.0, 4.0)

        # random rare outages
        if np.random.random() < 0.005:
            avail -= np.random.uniform(0.5, 3.0)

        avail = max(80.0, round(avail, 4))

        latency_p95 = max(80, np.random.normal(220, 50))
        if is_bf:
            latency_p95 *= np.random.uniform(1.4, 2.2)
        if is_major and service_name in ("ecommerce-web", "ecommerce-api"):
            latency_p95 *= np.random.uniform(3.0, 5.0)

        error_rate = max(0.001, np.random.exponential(0.15))
        if is_bf:
            error_rate *= np.random.uniform(2.0, 3.5)
        if is_major and service_name in ("ecommerce-web", "ecommerce-api", "checkout-service"):
            error_rate *= np.random.uniform(5, 12)

        sla_rows.append({
            "metric_date": day.strftime("%Y-%m-%d"),
            "service_name": service_name,
            "sla_target_pct": sla_target,
            "availability_pct": round(avail, 4),
            "latency_p95_ms": round(latency_p95, 1),
            "error_rate_pct": round(min(error_rate, 100), 3),
            "requests_count": int(np.random.lognormal(13, 0.8) * (3.5 if is_bf and "ecommerce" in service_name else 1.0)),
            "sla_breach": bool(avail < sla_target),
        })

sla_pdf = pd.DataFrame(sla_rows)
print(f"  -> {len(sla_pdf)} sla rows")

# =============================================================================
# 6) CHANGE REQUESTS
# =============================================================================
print("[6/6] Generating change requests...")

CHANGE_TYPES = ["normal", "standard", "emergency"]
CHANGE_PROBS = [0.55, 0.30, 0.15]

changes = []
for i in range(N_CHANGES):
    sid = np.random.choice(server_ids, p=server_weights)
    ctype = np.random.choice(CHANGE_TYPES, p=CHANGE_PROBS)
    if ctype == "emergency":
        success_rate = 0.78
    elif ctype == "normal":
        success_rate = 0.92
    else:
        success_rate = 0.97

    outcome = np.random.choice(["successful", "failed", "rolled_back"], p=[success_rate, (1 - success_rate) * 0.5, (1 - success_rate) * 0.5])

    days_back = int(np.random.uniform(0, 180))
    sched_date = END_DATE - timedelta(days=days_back)

    changes.append({
        "change_id": f"CHG-{i:05d}",
        "server_id": sid,
        "application": app_map[sid],
        "owner_team": team_map[sid],
        "change_type": ctype,
        "title": np.random.choice([
            "Patch de seguranca SO", "Upgrade de versao Kubernetes", "Deploy de hotfix",
            "Aumento de capacidade EBS", "Migracao para Cloud", "Renovacao certificado SSL",
            "Atualizacao de firmware", "Configuracao firewall", "Restore de backup",
            "Failover DR drill", "Tuning de banco", "Liberacao de feature toggle",
        ]),
        "outcome": outcome,
        "scheduled_at": sched_date.strftime("%Y-%m-%d %H:%M:%S"),
        "duration_minutes": int(max(5, np.random.exponential(45))),
        "approver": fake.name(),
        "implementer": fake.name(),
    })

changes_pdf = pd.DataFrame(changes)
print(f"  -> {len(changes_pdf)} changes")

# =============================================================================
# WRITE TABLES (Delta) - direto para acelerar Genie/dashboard
# =============================================================================
print("\n[write] Writing Delta tables...")

def write(df_pdf, name):
    sdf = spark.createDataFrame(df_pdf)
    full = f"{CATALOG}.{SCHEMA}.{name}"
    (sdf.write.mode("overwrite")
        .option("overwriteSchema", "true")
        .saveAsTable(full))
    print(f"  -> {full} ({sdf.count():,} rows)")

write(servers_pdf,  "servers")
write(incidents_pdf, "incidents")
write(alerts_pdf,    "alerts")
write(costs_pdf,     "cloud_costs")
write(sla_pdf,       "sla_metrics")
write(changes_pdf,   "change_requests")

# Comments to help Genie
print("\n[comments] Adding table/column comments for Genie...")

spark.sql(f"COMMENT ON TABLE {CATALOG}.{SCHEMA}.servers IS 'Inventario de servidores, VMs e recursos cloud da Ondolar (E-commerce, Lojas, Logistica, etc.)'")
spark.sql(f"COMMENT ON TABLE {CATALOG}.{SCHEMA}.incidents IS 'Incidentes de TI registrados (P1-P4) com causa raiz, tempo de resolucao e impacto'")
spark.sql(f"COMMENT ON TABLE {CATALOG}.{SCHEMA}.alerts IS 'Alertas de monitoramento (CPU, memoria, disco, latencia, erro) gerados pelas ferramentas de observabilidade'")
spark.sql(f"COMMENT ON TABLE {CATALOG}.{SCHEMA}.cloud_costs IS 'Custos diarios de cloud (AWS, Azure, GCP) por servico e business unit em BRL'")
spark.sql(f"COMMENT ON TABLE {CATALOG}.{SCHEMA}.sla_metrics IS 'Metricas diarias de SLA, disponibilidade e latencia dos servicos criticos'")
spark.sql(f"COMMENT ON TABLE {CATALOG}.{SCHEMA}.change_requests IS 'Mudancas (changes ITIL) executadas, com tipo, resultado e equipe responsavel'")

print("\n=== VALIDATION ===")
print(f"Servers per BU:\n{servers_pdf['business_unit'].value_counts()}")
print(f"\nIncidents priority dist:\n{incidents_pdf['priority'].value_counts(normalize=True).round(3)}")
bf_inc = incidents_pdf[(incidents_pdf['incident_date'] >= BF_START.strftime('%Y-%m-%d')) & (incidents_pdf['incident_date'] <= BF_END.strftime('%Y-%m-%d'))]
print(f"\nBlack Friday incidents ({BF_START.date()} a {BF_END.date()}): {len(bf_inc)} ({len(bf_inc)/len(incidents_pdf)*100:.1f}% do total)")
print(f"Cloud cost total (BRL): {costs_pdf['cost_brl'].sum():,.0f}")
print(f"SLA breaches: {sla_pdf['sla_breach'].sum()} dias-servico")
print("\nDONE!")
