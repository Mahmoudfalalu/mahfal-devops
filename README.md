# MAHFAL DevOps

**A lightweight, open-source toolkit for inspecting, checking, and backing up small-project infrastructure.**

MAHFAL DevOps is an early-stage Python CLI for independent developers and small teams managing Linux servers and web applications. It aims to make routine operational checks simple, transparent, and safe.

## Current status — v0.4.0

Implemented MVP features:

- **System report** — show OS, Python version, CPU count, memory (where available), disk usage, and uptime (where available).
- **HTTP health check** — request one HTTP(S) URL and report status, response time, and basic errors.
- **Multi-endpoint monitor** — run a one-time batch of HTTP checks from a JSON configuration; returns a non-zero exit code if any endpoint is unhealthy.
- **JSON output** — emit monitor results as JSON for scripts and automation.
- **Backup** — create a timestamped compressed archive of a directory, with an optional SHA-256 checksum file.\n- **Backup verification** — read and validate a `.tar.gz` archive without extracting it; verify its SHA-256 sidecar when present, or require one.\n- **Docker diagnostics** — read the Docker client version and container names, images, and states using read-only Docker CLI commands.

Monitoring currently runs when you invoke the command; it does not run continuously in the background and does not send alerts. Docker diagnostics require the Docker CLI and permission to access the Docker daemon. The project does **not** automatically change firewall rules, harden servers, deploy applications, or restore backups.

## Requirements

- Python 3.10+
- No third-party runtime dependencies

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

Show a system report:

```bash
mahfal system
```

Check one website:

```bash
mahfal health https://example.com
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

Inspect Docker (read-only):\n\n```bash\nmahfal docker\n```\n\nCreate a compressed backup:

```bash
mahfal backup ./my-app --output ./backups --checksum
```

You can also run it without installing:

```bash
python -m mahfal_devops system
python -m mahfal_devops health https://example.com
python -m mahfal_devops monitor examples/monitor.json --json
python -m mahfal_devops backup ./my-app --output ./backups --checksum\npython -m mahfal_devops verify ./backups/my-app-YYYYMMDDTHHMMSSZ.tar.gz --require-checksum
```

## Safety and privacy

- The system command only reads information; it does not modify system settings.
- Health and monitor commands make outbound HTTP(S) requests only to URLs in your command/configuration.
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
- [ ] Recurring schedules and alert integrations
- [x] Backup archive and checksum verification (verification does not extract files)\n- [ ] Safe restore workflow
- [ ] Docker Compose diagnostics and deeper resource metrics
- [ ] Deployment helpers with explicit confirmation
- [ ] Security baseline checks and hardening guidance
- [ ] Optional web dashboard

## License

MIT. See [LICENSE](LICENSE).
