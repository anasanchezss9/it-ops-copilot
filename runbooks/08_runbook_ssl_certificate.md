# Runbook: SSL Certificate Expiring or Expired

**ID**: RB-SEC-002
**Severity**: P1 (if already expired in production) / P3 (if close to expiry)
**Target MTTR**: 1 hour for emergencies, 1 day for preventive work
**Owner**: Information Security + SRE-Platform

## Symptoms

- `ssl_expiring` alert (fewer than 30 days remaining)
- Browser showing a "certificate not secure" warning
- TLS handshake failures (application logs)
- curl returning `SSL certificate problem`

## Identification

```bash
# Check the certificate of an endpoint
echo | openssl s_client -servername example.ondolar.com.br -connect example.ondolar.com.br:443 2>/dev/null | openssl x509 -noout -dates

# List certificates in AWS ACM
aws acm list-certificates --region sa-east-1

# List certificates in the Kubernetes cluster (cert-manager)
kubectl get certificates -A
kubectl describe certificate <name> -n <namespace>

# Check the TLS Secret
kubectl get secret <secret-name> -n <ns> -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -dates
```

## Emergency mitigation (already expired)

### Action 1: Find where the certificate lives

- ACM (AWS): automatic renewal for domains validated by DNS
- cert-manager (K8s): renews 30 days before expiry
- Manual on a server: .pem / .crt file on the host

### Action 2: Force renewal

#### cert-manager (Kubernetes)

```bash
# Force a new issuance
kubectl annotate certificate <name> -n <ns> cert-manager.io/issue-temporary-certificate="true" --overwrite

# Or delete the secret and let cert-manager regenerate it
kubectl delete certificate <name> -n <ns>
kubectl apply -f <cert-yaml>
```

#### ACM (AWS)

If DNS domain validation is used:
- Check the DNS records in Route53
- Re-import or recreate the certificate if the status is `FAILED`

#### Manual on a server

```bash
# Renew with certbot (Let's Encrypt)
sudo certbot renew --force-renewal

# Reload the web server
sudo nginx -t && sudo systemctl reload nginx
sudo systemctl reload apache2
```

### Action 3: Validate

```bash
echo | openssl s_client -servername example.ondolar.com.br -connect example.ondolar.com.br:443 2>/dev/null | openssl x509 -noout -dates
```

### Action 4: Update the load balancers

- ELB / ALB: attach the new certificate and remove the old one
- API Gateway: update the custom domain
- CloudFront: attach the new certificate (it must be in us-east-1)

## Prevention

1. Alerts at 60d / 30d / 7d
2. Certificate inventory with owners
3. Prefer cert-manager / ACM (automatic renewal)
4. Avoid self-signed certificates in production
5. Monthly audit of pending certificates

## Special cases

### Expiring wildcard

- Impact across multiple services
- Coordinate the deploy at every point where it is used
- Consider replacing it with specific certificates managed by cert-manager

### Certificate pinning

- Mobile apps may use certificate pinning
- Changing the pin requires coordinating an app release
- Use dual pinning (current + next) during the transition

### EV (Extended Validation)

- Manual renewal with the CA takes days
- Start 60 days in advance
- Keep direct contact with the CA
