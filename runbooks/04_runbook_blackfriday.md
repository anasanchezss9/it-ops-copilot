# Black Friday Operations - Ondolar

**ID**: RB-EVT-001
**Period**: T-30 days through D+3
**Owner**: SRE-Platform + all product squads

## Overview

Black Friday is the highest-volume event of the year for Ondolar's e-commerce.
Typical volume:
- Traffic: 4-5x the daily average
- Orders: 6-8x the daily average
- Revenue: 10-15% of the annual revenue in 4 days

## Pre-event (T-30 to T-7)

### Capacity

1. Review EKS production sizing
   - Raise `max_nodes` on all node groups by 50%
   - Validate reserved instances / savings plans
2. RDS Aurora
   - Consider a temporary upgrade of the instance class
   - Add extra replicas
3. CloudFront
   - Pre-warm the edges for the South America region
   - Raise the cache TTL for static content
4. Request an AWS quota increase for vCPU and Elastic IPs

### Testing

- Load: run a load test simulating 2x the expected peak
- Chaos: chaos engineering in pre-prod
- DR drill: fail over the Aurora RDS primary
- Backup test: full restore

### Communication

- Set up the war room (Slack channel #black-friday-warroom)
- 24/7 on-call rotation for SRE / DBA / Network / Cloud-Ops
- Share the runbooks with the new team

## During the event (D-1 to D+3)

### Heightened monitoring

- "BF-Live" dashboard in Grafana
- Sync every 30 minutes in the war room
- More sensitive alert thresholds
- A dedicated person reads logs in real time

### Special procedures

1. **Block non-essential deploys**
   - Only critical hotfixes approved by the IT Director
2. **Read-only mode for auxiliary services**
   - Turn off expensive BI reports
   - Pause non-critical ETL jobs
3. **More aggressive caching**
   - Longer TTL on the catalog
   - Stale-while-revalidate on CloudFront

### Incident response

- Every P1/P2 goes straight to the war room
- Time to customer communication: under 15 min
- Status page updated in real time
- Create a Jira issue for every incident, even if resolved quickly

## Post-event (D+4 to D+14)

1. Scale back the temporary contracted capacity
2. Run the overall postmortem
3. Update the runbooks with the learnings
4. Document the final metrics (DAU, RPS, conversion, MTTR)
5. Meet with finance to reconcile cloud costs

## Emergency contacts

- IT Director: rotation via PagerDuty
- AWS TAM: <to be filled in>
- DBA lead: rotation
- Network lead: rotation
- Corporate Communications: <to be filled in>
