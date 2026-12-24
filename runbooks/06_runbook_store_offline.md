# Runbook: Physical Store Offline (POS / VPN)

**ID**: RB-LOJA-001
**Severity**: P2 - High
**Affected applications**: loja-pos-sync, rede-loja-vpn
**Target MTTR**: 30 minutes
**Owner**: Store-Infra + Network

## Symptoms

- POS cannot sync orders
- The whole store is offline (VPN down)
- P2 tickets from the `Lojas Fisicas` (Physical Stores) business unit
- `service_down` alert on the store server

## Diagnosis

### Identify the store

Ondolar operates more than 1,000 stores. Each store has a code (for example, `LJ-0142`).

```bash
# Check the list of affected stores in monitoring
# Tool: Zabbix / SolarWinds
# Category: "Stores - Connectivity"
```

### Validate connectivity

1. From the store towards the data center:
   - Ping the store gateway to the data center core
   - Traceroute to find the point of failure
2. Check the status of the MPLS link / 4G backup link

### Problem types

| Symptom | Likely cause | Action |
|---------|------------------|--------|
| Whole store without network | MPLS link down | Call the carrier (Vivo/Claro/Algar) and activate 4G |
| Only some POS terminals | Local switch | Reboot the switch, check the cables |
| POS cannot log in to AD | AD domain controller unavailable | See runbook RB-AD-001 |
| Sync error 503 | loja-pos-sync API down | Restart the service, check the logs |

## Mitigation

### Scenario 1: MPLS link down

1. Confirm the status with the carrier NOC (dedicated channel)
2. Check whether the 4G/LTE failover activated automatically
3. If it did not: activate it manually through the SD-WAN console
4. If the store has POS offline mode: tell the store manager to use offline sales
5. Keep monitoring until the carrier restores the link

### Scenario 2: loja-pos-sync service error

```bash
kubectl get pods -n lojas -l app=loja-pos-sync
kubectl logs -n lojas -l app=loja-pos-sync --tail=100
kubectl rollout restart deployment/loja-pos-sync -n lojas
```

After the restart, check the `loja-pos-events` SQS sync queue.

### Scenario 3: Store database problem

- The store has a local SQLite cache
- If the central database is down, the store keeps operating offline for up to 24 hours
- When the database is back, run `loja-resync-script.sh` to sync pending items

## Communication

- Notify the store manager on WhatsApp through the `lojas-tech-status` channel
- Update the status on the internal stores portal
- If more than 10 stores are affected at once: escalate to the war room

## Post-incident

1. Record the store's offline time in the SLA spreadsheet
2. Estimate the financial impact (average sales per hour)
3. If the problem recurs: open an improvement project with Network
