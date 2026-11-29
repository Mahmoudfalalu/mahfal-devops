# MAHFAL DevOps

**A lightweight, open-source toolkit for inspecting, checking, and backing up small-project infrastructure.**

MAHFAL DevOps is an early-stage Python CLI for independent developers and small teams managing Linux servers and web applications. It aims to make routine operational checks simple, transparent, and safe.

## Current status — v0.18.0

Implemented MVP features:

- **Remote VPS monitoring over SSH** — collect a one-time CPU utilization, RAM, root filesystem, load-average, and uptime snapshot from a Linux VPS using a fixed Python 3 standard-library script. Strict host-key verification and batch authentication are enabled; no remote settings or files are changed.

- **SSH connection check** — use the local OpenSSH client in batch mode to test a VPS connection and read its OS/kernel string with a fixed `uname -a` command. Strict host-key verification remains enabled; no password prompts, key uploads, or remote configuration changes.

- **GUI task runner** — run allowlisted local diagnostics and read-only VPS checks from the browser, view structured results, and review a browser-tab task history. Arbitrary shell commands are not accepted; task execution is enabled only when the dashboard binds to localhost.
- **Local web dashboard** — serve a responsive, dependency-free control center for feature discovery, local CPU/RAM/disk/security snapshots, and approved task execution. It binds to `127.0.0.1` by default and refreshes telemetry every 15 seconds.
- **System journal logs** — read recent systemd journal entries, optionally filtered by a unit; this is read-only and requires journalctl access.
- **Linux resource snapshot** — sample CPU utilization and report memory usage/availability and 1/5/15-minute load averages using Linux procfs. This is an on-demand snapshot, not continuous monitoring.
- **Disk capacity check** — report filesystem total, used, and free bytes plus configurable warning/critical usage thresholds. This is a point-in-time check of one existing directory.
- **System report** — show OS, Python version, CPU count, memory (where available), disk usage, and uptime (where available).
- **HTTP health check** — request one HTTP(S) URL and report status, response time, and basic errors.
- **Multi-endpoint monitor** — run a one-time batch of HTTP checks from a JSON configuration; returns a non-zero exit code if any endpoint is unhealthy.
- **JSON output** — emit monitor results as JSON for scripts and automation.
- **Read-only Linux security snapshot** — inspect effective SSH settings, available firewall status, and listening socket entries when the relevant system tools are installed. This is a lightweight snapshot, not a full security audit or vulnerability scan.
- **DNS lookup and DNS record scan** — resolve A/AAAA addresses and query common A, AAAA, MX, NS, TXT, CAA, and SOA records with `dig`. The record scan is not subdomain brute forcing or a zone transfer.
- **Network route tracing** — run a bounded traceroute/tracepath with a configurable hop limit.
- **WHOIS lookup** — query public domain or IP registration data using the local whois client.
- **Ping and TCP port check** — send up to four ICMP probes or test one explicitly selected TCP port; no port-range scanning.
- **Reverse DNS** — look up the PTR hostname for one IPv4 or IPv6 address.
- **TLS certificate inspection** — connect to an HTTPS host, verify its certificate using the system trust store, and report issuer, subject, TLS version, expiry, and remaining days. A configurable warning threshold determines the health result.
- **Backup** — create a timestamped compressed archive of a directory, with an optional SHA-256 checksum file.
- **Backup verification** — read and validate a `.tar.gz` archive without extracting it; verify its SHA-256 sidecar when present, or require one.
- **Docker diagnostics** — read the Docker client version and container names, images, and states using read-only Docker CLI commands.
- **Docker Compose inventory** — list Compose projects and their reported status using `docker compose ls`; this does not start, stop, build, or modify containers.
- **Docker container resource snapshot** — read one-time CPU, memory, network I/O, block I/O, and process-count metrics for running containers using `docker stats --no-stream`.
- **VPS deployment preflight** — inspect a project directory for common runtime manifests, container configuration, environment templates, secret-ignore patterns, and deployment documentation. It does not execute project code or deploy anything.

Monitoring currently runs when you invoke the command; it does not run continuously in the background and does not send alerts. TLS inspection requires outbound network access to the target host's TLS port (443 by default). Docker and Compose diagnostics require the Docker CLI, the Compose plugin, and permission to access the Docker daemon. Docker resource statistics report running containers only and are a one-time snapshot, not historical monitoring. The deployment preflight is static and advisory; it does not validate application behavior, install dependencies, change server settings, or deploy applications. The project does **not** automatically change firewall rules, harden servers, deploy applications, or restore backups. The logs command requires systemd's journalctl and may show only entries the current user is permitted to read.

## Requirements

- Python 3.10+
- No third-party Python runtime dependencies
- Optional system utilities for expanded network diagnostics: `dig` (DNS record scan), `traceroute` or `tracepath` (route tracing), `whois` (registration lookup), and `ping` (ICMP reachability). The core CLI and other features do not require these utilities.

## Install

From a clone of this repository:

```bash
python -m pip install .
```

For development and tests:

```bash
python -m pip install -e ".[dev]"
```

## Usage

Show the installed MAHFAL DevOps version:

\`\`\`bash
mahfal --version
\`\`\`


Collect a one-time read-only resource snapshot from a Linux VPS (Python 3 is required on the VPS):

```bash
mahfal remote-monitor 203.0.113.10 --user ubuntu
mahfal remote-monitor 203.0.113.10 --user ubuntu --identity ~/.ssh/id_ed25519 --json
```

The remote monitor requires SSH access, a trusted host key, and Python 3 on the VPS. It reports CPU utilization sampled over one second, memory, root filesystem capacity, load averages, and uptime. It is a one-time snapshot, not continuous monitoring or alerting. It does not upload files, read environment secrets, or change server settings.

Test an SSH connection to a VPS and read basic remote system information:

```bash
mahfal ssh-check 203.0.113.10 --user ubuntu
mahfal ssh-check example.com --user deploy --port 2222
mahfal ssh-check example.com --user deploy --identity ~/.ssh/id_ed25519 --timeout 15
```

The SSH command requires the OpenSSH client and a previously trusted host key in your local known-hosts file. It uses batch mode and strict host-key checking; it will not prompt for or store passwords. The optional identity path points to a private key already on your device. The key contents are never read by MAHFAL DevOps or uploaded. This first SSH milestone runs only the fixed, read-only `uname -a` command; it is not a general remote shell or deployment engine.


Read recent system journal entries (systemd-based Linux servers):

```bash
mahfal logs
mahfal logs --lines 100
mahfal logs --unit ssh.service --lines 50
```

Run a read-only Linux security snapshot:

```bash
mahfal security
```

Show a system report:

```bash
mahfal system
```

Inspect CPU, memory, and load on Linux (CPU sampling takes one second by default):

```bash
mahfal resources
mahfal resources --interval 2
```

Check one website:

```bash
mahfal health https://example.com
```

Scan common DNS records (requires `dig`; no brute-force enumeration):

```bash
mahfal dnsscan example.com
```

Trace the route to a host (requires `traceroute` or `tracepath`):

```bash
mahfal traceroute example.com
mahfal traceroute example.com --max-hops 12 --timeout 1
```

Look up domain or IP registration data (requires the `whois` utility):

```bash
mahfal whois example.com
```

Check reachability and one TCP port:

```bash
mahfal ping example.com
mahfal port-check example.com 443
mahfal reverse-dns 1.1.1.1
```

Resolve a hostname using the system DNS resolver:

```bash
mahfal dns example.com
```

Inspect an HTTPS certificate:

```bash
mahfal tls example.com
mahfal tls example.com --warning-days 14
mahfal tls example.com --port 8443 --timeout 8
```

Run several endpoint checks:

```bash
mahfal monitor examples/monitor.json
```

Print machine-readable monitor results:

```bash
mahfal monitor examples/monitor.json --json
```

Example configuration:

```json
{
  "checks": [
    {"name": "Main website", "url": "https://example.com", "timeout": 8},
    {"name": "Project API", "url": "https://api.example.com/health", "timeout": 5}
  ]
}
```

Inspect a project before VPS deployment (static and read-only):

```bash
mahfal deploy-check ./my-app
mahfal deploy-check ./my-app --json
```

The check detects common application manifests and flags missing deployment documentation or environment templates. It never reads `.env` contents or executes project code.

Show one-time resource statistics for running Docker containers (read-only):

```bash
mahfal docker-stats
```

List Docker Compose projects (read-only):

```bash
mahfal compose
```

Inspect Docker (read-only):

```bash
mahfal docker
```

Create a compressed backup:

```bash
mahfal backup ./my-app --output ./backups --checksum
```

Verify a backup:

```bash
mahfal verify ./backups/my-app-YYYYMMDDTHHMMSSZ.tar.gz --require-checksum
```

You can also run it without installing:

```bash
python -m mahfal_devops system
python -m mahfal_devops security
python -m mahfal_devops health https://example.com
python -m mahfal_devops monitor examples/monitor.json --json
python -m mahfal_devops backup ./my-app --output ./backups --checksum
python -m mahfal_devops verify ./backups/my-app-YYYYMMDDTHHMMSSZ.tar.gz --require-checksum
```

## Safety and privacy

- The SSH check uses OpenSSH batch mode, strict host-key verification, and a fixed read-only remote command; it does not upload keys or modify the server.\n- The SSH check uses OpenSSH batch mode, strict host-key verification, and a fixed read-only remote command; it does not upload keys or modify the server.
- The system, resources, disk, security, and Docker commands only read information; the security snapshot invokes read-only inspection commands and does not change SSH, firewall, or service settings; they do not modify system settings or containers.
- Health and monitor commands make outbound HTTP(S) requests only to URLs in your command/configuration.
- DNS lookup uses the device or server system resolver and does not send application requests.
- DNS record scans query only common public DNS record types using `dig`; they do not brute-force subdomains or attempt zone transfers.
- Traceroute and ping send bounded diagnostic network probes. Use them only on networks and systems you are authorized to test.
- WHOIS sends the queried domain or IP to a registry or WHOIS service; do not submit confidential hostnames.
- TCP port check connects to exactly one port selected by the operator; it does not scan port ranges.
- TLS inspection opens a TLS connection to the hostname and port you specify; it does not send application data or bypass certificate verification.
- Monitor configuration is local JSON; results are printed locally and are not uploaded.
- Backup archives are written only to the output directory you specify (default: `./backups`).
- Backup does not delete or modify source files.
- Do not include secrets, private keys, credentials, or personal data in backups unless you have an appropriate secure storage and retention plan.
- This MVP does not upload data anywhere.

## Development

Run tests:

```bash
python -m unittest discover -s tests -v
```

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting changes and [SECURITY.md](SECURITY.md) to report a vulnerability.

## Roadmap

- [x] One-time multi-endpoint HTTP monitoring
- [x] JSON output for monitoring results
- [x] HTTPS TLS certificate expiry inspection
- [x] DNS hostname lookup and common DNS record inspection
- [x] Bounded traceroute, WHOIS, ping, single TCP port check, and reverse DNS
- [x] Read-only Linux security snapshot
- [x] Filesystem capacity thresholds
- [x] Linux CPU, memory, and load snapshot
- [ ] Recurring schedules and alert integrations
- [x] Backup archive and checksum verification (verification does not extract files)
- [ ] Safe restore workflow
- [x] Read-only Docker Compose project inventory
- [x] One-time Docker container CPU, memory, network, block I/O, and process metrics
- [x] Read-only VPS deployment preflight checklist
- [ ] Guided deployment execution with explicit confirmation
- [x] SSH connectivity check with strict host-key verification and read-only remote system information\n- [x] One-time remote CPU, memory, disk, load, and uptime monitoring over SSH
- [ ] Security baseline checks and hardening guidance
- [x] Optional local read-only web dashboard
- [x] Read-only system journal log inspection

## License

MIT. See [LICENSE](LICENSE).
