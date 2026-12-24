# Cloud Cost Optimization Policy - Ondolar

**ID**: RB-COST-001
**Owner**: Cloud-Ops + FinOps
**Review**: quarterly

## Principles

1. **Pay only for what you use** - eliminate idle resources
2. **Reserve what is predictable** - savings plans / reserved instances
3. **Spot / preemptible for fault-tolerant workloads**
4. **Complete tagging** - every resource needs business_unit, owner_team and environment tags
5. **Visibility** - daily dashboards per business unit

## Mandatory policies

### Tagging

Every AWS / Azure / GCP resource creation MUST include these tags:

| Tag | Accepted values | Required |
|-----|------------------|--------------|
| `business_unit` | E-commerce, Lojas Fisicas (Physical Stores), Logistica (Logistics), Financeira (Finance), Backoffice, Plataforma (Platform), Seguranca (Security) | Yes |
| `environment` | production, staging, development, dr | Yes |
| `owner_team` | squad name | Yes |
| `cost_center` | finance cost code | Yes |
| `application` | application name | Yes |

Untagged resources are audited weekly and may be removed.

### Right-sizing

- Monthly audit of actual usage vs provisioned capacity
- VMs with average CPU below 10% for 14 days must be resized
- RDS / Aurora: consolidate shared instances in non-production environments

### Reservations

- 70% of the forecast baseline must be covered by a 1-year savings plan or RI
- Quarterly review of coverage

### Spot / Preemptible

- Batch and non-critical workloads: use Spot by default
- EKS: keep at least one spot node group
- Glue / Dataproc / etc.: spot by default

### Automated cleanup

- EBS snapshots: keep only 30 days for non-production
- Old AMIs: delete after 90 days
- EBS volumes unattached for more than 7 days: alert the owner
- ELBs with no traffic for 30 days: delete
- Lambdas never executed in 90 days: delete

## Dashboards and alerts

- `cloud_costs_daily` dashboard per business unit
- Alert when the daily cost of a business unit rises more than 30% versus its 7-day average
- Alert when a new service appears in the top 10 by cost
- Weekly summary by email for leadership

## Approval process

| Estimated monthly cost | Approver |
|------------------------|-------------|
| Up to R$ 5,000 | Squad lead |
| R$ 5,000 - R$ 30,000 | Area lead + Cloud-Ops |
| R$ 30,000 - R$ 100,000 | IT Director |
| Above R$ 100,000 | CTO + CFO |

## FinOps reports

- Weekly: top 10 services, top 10 business units, anomalies
- Monthly: review with each business unit
- Quarterly: strategic review of coverage and optimization

## Cost reduction levers (in priority order)

1. **Eliminate waste**: idle resources, untagged resources, resources without an owner
2. **Right-sizing**: reduce size where usage is low
3. **Reservations**: increase savings plan coverage
4. **Architecture**: move to serverless where appropriate
5. **Negotiate with the cloud provider**: enterprise contracts, EDP
