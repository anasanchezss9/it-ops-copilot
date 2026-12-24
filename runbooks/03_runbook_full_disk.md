# Runbook: Full Disk (disk_full)

**ID**: RB-OS-001
**Severity**: P2 - High
**Target MTTR**: 15 minutes
**Owner**: SRE-Platform / Cloud-Ops

## Symptoms

- `disk_full` alert (usage above 85%) in monitoring
- Application failing to write logs
- `No space left on device` errors
- Database in a degraded state

## Linux diagnosis

```bash
df -h
du -sh /var/* 2>/dev/null | sort -rh | head -20
du -sh /var/log/* 2>/dev/null | sort -rh | head -20
sudo lsof | grep deleted | head -20    # files already deleted but still open
```

## Immediate mitigation

### Action 1: Clean old logs

```bash
sudo journalctl --vacuum-time=7d
sudo find /var/log -type f -name "*.gz" -mtime +14 -delete
sudo find /var/log -type f -name "*.log.*" -mtime +30 -delete
```

### Action 2: Clean Docker

```bash
docker system prune -a --volumes -f
```

### Action 3: Clean packages / cache

```bash
# Ubuntu/Debian
sudo apt-get clean
sudo apt-get autoremove -y

# RHEL/CentOS
sudo dnf clean all
```

### Action 4: Truncate open files

If a process holds a deleted file open, restart the service or run:

```bash
truncate -s 0 /proc/<pid>/fd/<n>
```

## Long-term fix

### Cloud (AWS EBS / Azure Disk / GCP PD)

1. Increase the volume size
   - AWS: `aws ec2 modify-volume --volume-id vol-xxx --size <new_size>`
   - On the Linux OS: `sudo growpart /dev/nvme0n1 1 && sudo resize2fs /dev/nvme0n1p1`
2. Move data to a separate volume
3. Configure more aggressive log rotation
4. Consider exporting logs to S3 / Blob

### On-premises

1. Add a physical disk or expand the storage LUN
2. Move heavy data to NAS / shared storage
3. Enforce per-application log quotas

## Prevention

- Alert at 70% (warning) and 85% (critical)
- Log rotation configured on all hosts (logrotate or systemd-journald)
- Weekly cleanup job
- Per-host capacity dashboard in Grafana
