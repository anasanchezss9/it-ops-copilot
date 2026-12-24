# Runbook: E-commerce Outage (P1)

**ID**: RB-ECOM-001
**Severity**: P1 - Critical
**Affected applications**: ecommerce-web, ecommerce-api, checkout-service
**Target MTTR**: 30 minutes
**Owner**: Squad-Checkout / SRE-Platform
**Last review**: current quarter

## Symptoms

- Home page returns 5xx or times out
- checkout-service error rate above 5%
- ecommerce-api P95 latency above 2000 ms
- Availability alerts firing for the ecommerce-web service in Datadog
- Rise in P1 tickets in the Application category

## Prerequisites

- Access to the AWS console, account `ondolar-prod`
- Access to Grafana: https://grafana.ondolar.local
- kubectl permission on the `eks-ecom-prod` cluster
- Access to the PagerDuty runbook (war room)

## Diagnostic flow

1. Check the global status on the internal Status Page
   - If the status page already shows an incident, open the war room immediately
2. Check the metrics in Grafana - dashboard "ECOM-Overview"
   - P95 latency
   - Error rate
   - Requests per second (RPS)
3. Check the health of the checkout-service pods
   ```
   kubectl get pods -n ecommerce -l app=checkout-service
   kubectl top pods -n ecommerce -l app=checkout-service
   ```
4. Look at recent logs
   ```
   kubectl logs -n ecommerce -l app=checkout-service --tail=200
   ```
5. Check the health of the upstream payment-gateway
6. Check the `checkout-orders-queue` SQS queue - messages in flight

## Common causes

### Cause 1: Memory leak in checkout-service

**Diagnosis**: pods in `OOMKilled` state, high restart count.

**Mitigation**:
1. `kubectl rollout restart deployment/checkout-service -n ecommerce`
2. Raise the memory request/limit via the HPA
3. Open an incident so the squad can investigate the memory leak

### Cause 2: Slow database

**Diagnosis**: latency on queries against the RDS Aurora `ecom-prod-aurora` cluster.

**Mitigation**:
1. Check slow queries in Performance Insights
2. Kill long-running connections if needed
3. Fail over to the replica if the primary is stuck:
   ```
   aws rds failover-db-cluster --db-cluster-identifier ecom-prod-aurora
   ```

### Cause 3: payment-gateway failure

**Diagnosis**: payment-gateway returning 503 or timing out.

**Mitigation**:
1. Trip the circuit breaker through the feature flag `payment-fallback-mode`
2. Enable the retry queue
3. Page the payments squad through PagerDuty

### Cause 4: Insufficient capacity (auto-scaling exhausted)

**Diagnosis**: HPA at its maximum, nodes out of capacity, `FailedScheduling` events.

**Mitigation**:
1. Raise the HPA maximum
2. Trigger the Cluster Autoscaler manually
3. Check the vCPU quota in the AWS account

## Rollback / escalation

- If not recovered in 15 minutes: escalate to the On-call Lead
- If it persists for 30 minutes: page the IT Director and activate the communication plan
- Keep the status page updated every 15 minutes

## Post-incident

1. Open an RCA within 24 hours
2. Update the `incidents` table with the final root cause
3. Create corrective actions in Jira
4. Present the postmortem at the next SRE meeting
