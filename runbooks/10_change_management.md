# Change Management - Ondolar

**ID**: RB-CHG-001
**Owner**: Platform + ITIL Office

## Change types

### Standard

- Pre-approved, low risk
- Examples: non-critical patch, user creation, deploy of an already-tested feature
- Automatic approval (peer review)
- Window: any time

### Normal

- Medium risk, requires planning
- Examples: version upgrade, configuration change, new application deploy
- Approval: weekly CAB (Tuesday 14:00)
- Window: 22:00-06:00 BRT on business days or weekends

### Emergency

- Response to an ongoing incident or imminent risk
- Examples: critical hotfix, security containment, emergency restore
- Approval: ECAB (Emergency CAB) via PagerDuty / WhatsApp
- Window: immediate, but with prior communication

## Process

### 1. Planning

Every change must have:
- **Description**: what will be done
- **Justification**: why it is needed
- **Risk**: high / medium / low
- **Implementation plan**: detailed steps
- **Rollback plan**: how to revert if something goes wrong
- **Validation plan**: how to check that it worked
- **Window**: date, start time and estimated duration
- **Executor**: the person who runs the change
- **Approver**

### 2. Approval

| Type | Approver | SLA |
|------|------------|-----|
| Standard | Peer review | 1 business day |
| Normal | CAB | Every Tuesday 14:00 |
| Emergency | ECAB | 1 hour |

### 3. Communication

- Changes with impact: communicate 5 days in advance in #ondolar-changes
- Changes with a downtime window: notify users by email / Slack 48 hours in advance
- Black Friday: change freeze from D-7 to D+5

### 4. Execution

- Always 2 people (a pair, so you can escalate if something goes wrong)
- War room open for Tier-0 changes
- Keep logs of everything in the change's Jira ticket

### 5. Validation

- Functional tests documented
- Monitoring for 30 minutes after the change
- Automated smoke tests whenever possible

### 6. Rollback

- If something goes wrong: roll back immediately
- Rollback during an emergency window does not need new approval

## KPIs

- Change success rate: target > 92%
- Changes that caused an incident: target < 5%
- Emergency changes: target < 15% of total
- Average approval time: target < 48 hours for normal changes

## Mandatory freezes

- Black Friday (T-7 to D+5)
- Christmas / year end (December 15 to January 5)
- Mother's Day (T-3 to D+1) - high retail seasonality
- Any commercial event classified as Tier-0

During a freeze: only emergency changes approved by the IT Director.

## Why do changes fail?

Top 5 historical reasons:
1. Rollback plan not tested
2. Changes during Black Friday (overrides)
3. Lack of communication with upstream / downstream squads
4. Window too tight
5. Hidden dependency (config, certificate, DNS)

## How to improve

- Postmortem for every failed change
- Blameless culture
- Update the runbooks with the learnings
- Quarterly training for change managers
