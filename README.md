# MAHFAL DevOps

**A lightweight, open-source toolkit for inspecting, checking, and backing up small-project infrastructure.**

MAHFAL DevOps is an early-stage Python CLI for independent developers and small teams managing Linux servers and web applications. It aims to make routine operational checks simple, transparent, and safe.

## Current status

This repository contains the first working MVP:

- **System report** — show OS, Python version, CPU count, memory (where available), disk usage, and uptime (where available).
- **HTTP health check** — request a URL and report status, response time, and basic errors.
- **Backup** — create a timestamped compressed archive of a directory, with an optional SHA-256 checksum file.

The project does **not** automatically change firewall rules, harden servers, deploy applications, or restore backups yet. Those are possible future features, not current capabilities.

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

Check a website:

```bash
mahfal health https://example.com
```

Create a compressed backup:

```bash
mahfal backup ./my-app --output ./backups
```

Write a SHA-256 checksum alongside the archive:

```bash
mahfal backup ./my-app --output ./backups --checksum
```

You can also run it without installing:

```bash
python -m mahfal_devops system
python -m mahfal_devops health https://example.com
python -m mahfal_devops backup ./my-app --output ./backups
```

## Safety and privacy

- The system command only reads information; it does not modify system settings.
- The health command makes one HTTP(S) request to the URL you provide.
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

- [ ] Configurable monitoring checks and recurring schedules
- [ ] Backup retention and verified restore workflow
- [ ] Docker Compose diagnostics
- [ ] Deployment helpers with explicit confirmation
- [ ] Security baseline checks and hardening guidance
- [ ] Structured JSON output and dashboard

## License

MIT. See [LICENSE](LICENSE).
