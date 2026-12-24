# Infrastructure Architecture Overview - Ondolar

**ID**: ARQ-001
**Owner**: Platform + SRE
**Audience**: new members of the IT infrastructure team

## Overview

Ondolar runs a hybrid multi-cloud architecture:
- **AWS** (main cloud, ~40% of consumption) - region `sa-east-1`
- **Azure** (~25%) - region `brazilsouth`
- **GCP** (~10%) - region `southamerica-east1`
- **On-premises data centers** (~25%) - DC-SP (primary) and DC-RJ (DR)

## Business units and their services

| Business unit | Main applications | Owning team |
|---------------|------------------------|--------------|
| E-commerce | ecommerce-web, ecommerce-api, checkout-service, search-elastic, catalog-service | Squad-Checkout, Squad-Catalog |
| Physical Stores (Lojas Fisicas) | loja-pos-sync, rede-loja-vpn, ad-domain-controller | Store-Infra |
| Logistics (Logistica) | logistica-tms, wms-armazem, frete-calc | Squad-Logistica |
| Finance (Financeira) | payment-gateway, antifraude, credito-financeira | Squad-Pagamentos |
| Back office | erp-sap, rh-payroll, crm-salesforce-conn | Backoffice-IT |
| Platform (Plataforma) | monitor-collector, backup-service, bi-datalake-conn | SRE-Platform |
| Security (Seguranca) | ad-domain-controller, siem-collector | Information Security |

## Technology stack

### Compute

- **Cloud (AWS / Azure / GCP)**: virtual machines (EC2, VMs), Kubernetes (EKS, AKS, GKE)
- **On-prem**: VMware vSphere, Dell PowerEdge servers
- **Serverless**: AWS Lambda, Azure Functions

### Databases

- **OLTP**: Aurora MySQL (e-commerce), SQL Server (ERP, stores), PostgreSQL (logistics)
- **NoSQL**: DynamoDB (cart), Redis (cache, sessions)
- **Analytics**: Databricks (data lake), Snowflake (legacy, being retired)

### Messaging

- AWS SQS / SNS (e-commerce, events)
- Apache Kafka self-hosted (logistics streaming)
- Azure Service Bus (SAP integration)

### Observability

- **Metrics**: Datadog (cloud) + Zabbix (on-prem)
- **Logs**: centralized ELK Stack (~100 TB per month)
- **APM**: Datadog APM
- **Tracing**: OpenTelemetry
- **Alerting**: PagerDuty integrated with Datadog and Zabbix

### CI/CD

- GitLab self-hosted
- ArgoCD for Kubernetes
- Terraform for IaC
- Ansible for on-prem provisioning

### Security

- AWS WAF / Cloudflare (e-commerce)
- CrowdStrike EDR
- Splunk SIEM
- HashiCorp Vault (secrets)
- CyberArk (PAM)

## Connectivity

- **MPLS** between the data centers and the cloud (AWS Direct Connect, Azure ExpressRoute, GCP Interconnect)
- **SD-WAN** between stores and the data center (primary MPLS link + 4G/LTE backup)
- Redundant **site-to-site VPN** DC-SP <-> DC-RJ

## DR policy

- DC-SP is primary, DC-RJ is secondary for critical on-prem systems
- Cloud: multi-AZ by default, multi-region for Tier-0 services (e-commerce, payments)
- Tier-0 RPO: 5 minutes
- Tier-0 RTO: 30 minutes

## Public SLA by service

- E-commerce (web/api): 99.95%
- Checkout / Payments: 99.99%
- Catalog: 99.90%
- Search: 99.50%
- ERP: 99.90%
- Stores (POS sync): 99.50%

## Maintenance windows

- Critical production: 02:00-05:00 BRT, never during Black Friday or commercial peaks
- Non-critical production: 22:00-06:00 BRT, weekends
- Emergency changes: approval from the extraordinary CAB via PagerDuty

## Onboarding a new team member

1. Access to the Slack #platform and #sre channels
2. AWS / Azure / GCP accounts via SSO
3. Access to the internal Confluence (https://confluence.ondolar.local)
4. Runbook wiki (this document set)
5. Buddy assignment for 4 weeks
