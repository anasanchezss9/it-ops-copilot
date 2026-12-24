# Infrastructure Security Policy - Ondolar

**ID**: RB-SEC-001
**Owner**: Information Security
**Compliance**: LGPD, PCI-DSS (for payment-gateway)

## Access

### Production

- Production access only through the bastion / SSM Session Manager
- MFA mandatory for all administrative access
- Privileged access through PAM (CyberArk)
- Access logs retained for 1 year

### Password policy

- Minimum length: 14 characters
- Rotation every 90 days for privileged accounts
- Reuse of the last 12 passwords is forbidden
- Lockout after 5 failed attempts

## Patches and vulnerabilities

- Critical OS patches: applied within 72 hours in production
- High OS patches: applied within 14 days
- Application vulnerabilities (SAST/DAST): fixed within 30 days for critical findings
- Inventory with Tanium / Qualys

## SSL certificates

- Renewal 30 days before expiry
- Automatic alerts 60 / 30 / 7 days before expiry
- Automated rotation via cert-manager (Kubernetes) and ACM (AWS)
- No self-signed certificates in production

## Backup and DR

- RPO: 1 hour for critical data, 24 hours for low-criticality data
- RTO: 4 hours for critical services
- Restore tests: quarterly
- Backups stored in an alternative region
- Backups encrypted at rest

## Security incident response

### Classification

| Severity | Example | Response time |
|--------------|----------|---------------------|
| Critical | Data leak, ransomware | Immediate |
| High | Successful unauthorized access attempt | 1 hour |
| Medium | Access attempt blocked several times | 4 hours |
| Low | Pending security patch | 24 hours |

### Flow

1. Detection -> SOC or automatic alert
2. Triage -> Information Security classifies within 30 minutes
3. Containment -> isolate the host, revoke credentials
4. Eradication -> remove the threat, apply patches
5. Recovery -> restore from a clean backup
6. Postmortem -> RCA, improvements, training

## LGPD compliance

- Personal data must be classified in the data inventory
- Data deletion (right to be forgotten): automated process within 30 days
- Logs containing personal data are redacted / masked
- DPO: <to be filled in>

## PCI-DSS (Payments)

- Network segmentation of the payment-gateway
- 24x7 monitoring with SIEM
- Annual penetration test
- Annual QSA audit
- Card tokenization - never store the PAN in plain text
