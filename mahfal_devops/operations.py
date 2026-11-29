"""Read-only diagnostics, HTTP checks, backup creation, and backup verification."""

import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import tarfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


def system_report() -> dict[str, str]:
    report = {
        "Operating system": platform.platform(),
        "Python": platform.python_version(),
        "CPU count": str(os.cpu_count() or "unknown"),
    }
    try:
        memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        report["Total memory"] = f"{memory / (1024 ** 3):.2f} GiB"
    except (AttributeError, OSError, ValueError):
        report["Total memory"] = "unavailable"
    try:
        usage = shutil.disk_usage(Path.cwd())
        report["Disk free"] = f"{usage.free / (1024 ** 3):.2f} GiB"
        report["Disk total"] = f"{usage.total / (1024 ** 3):.2f} GiB"
    except OSError:
        report["Disk usage"] = "unavailable"
    try:
        with open("/proc/uptime", encoding="ascii") as handle:
            seconds = float(handle.read().split()[0])
        report["Uptime"] = f"{seconds / 3600:.1f} hours"
    except (OSError, ValueError, IndexError):
        report["Uptime"] = "unavailable on this platform"
    return report


def health_check(url: str, timeout: float = 10.0) -> dict[str, object]:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must be a valid http:// or https:// address")
    if timeout <= 0:
        raise ValueError("Timeout must be greater than zero")
    request = urllib.request.Request(url, headers={"User-Agent": "MAHFAL-DevOps/0.3.0"})
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            return {"url": url, "status": status, "response_ms": round((time.monotonic()-started)*1000, 2), "healthy": 200 <= status < 400}
    except urllib.error.HTTPError as exc:
        return {"url": url, "status": exc.code, "response_ms": round((time.monotonic()-started)*1000, 2), "healthy": False, "error": str(exc.reason)}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"url": url, "status": "unreachable", "response_ms": round((time.monotonic()-started)*1000, 2), "healthy": False, "error": str(exc)}


def run_monitor(config_path: str | os.PathLike[str]) -> list[dict[str, object]]:
    """Run one HTTP check for each endpoint in a JSON configuration file."""
    path = Path(config_path).expanduser()
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read monitor configuration: {exc}") from exc
    if not isinstance(config, dict) or not isinstance(config.get("checks"), list) or not config["checks"]:
        raise ValueError('Monitor config must be an object with a non-empty "checks" array')
    results = []
    for index, item in enumerate(config["checks"], start=1):
        if not isinstance(item, dict) or not isinstance(item.get("url"), str):
            raise ValueError(f"Check {index} must be an object containing a URL")
        name = item.get("name") or item["url"]
        timeout = item.get("timeout", 10)
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or timeout <= 0:
            raise ValueError(f"Check {index} has an invalid timeout")
        result = health_check(item["url"], timeout=float(timeout))
        result["name"] = str(name)
        results.append(result)
    return results


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_backup(source: str | os.PathLike[str], output_dir: str | os.PathLike[str] = "./backups", checksum: bool = False) -> tuple[Path, str | None]:
    source_path = Path(source).expanduser().resolve()
    if not source_path.exists() or not source_path.is_dir():
        raise ValueError(f"Source must be an existing directory: {source_path}")
    output_path = Path(output_dir).expanduser().resolve()
    if output_path == source_path or source_path in output_path.parents:
        raise ValueError("Output directory cannot be inside the source directory")
    output_path.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive_path = output_path / f"{source_path.name}-{stamp}.tar.gz"
    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(source_path, arcname=source_path.name)
    checksum_value = None
    if checksum:
        checksum_value = _sha256(archive_path)
        archive_path.with_suffix(archive_path.suffix + ".sha256").write_text(
            f"{checksum_value}  {archive_path.name}\n", encoding="utf-8"
        )
    return archive_path, checksum_value


def verify_backup(archive_path: str | os.PathLike[str], require_checksum: bool = False) -> dict[str, object]:
    """Validate a gzip tar archive and, when present, its SHA-256 sidecar.

    Files are read for integrity checking but are never extracted.
    """
    path = Path(archive_path).expanduser()
    if not path.is_file():
        raise ValueError(f"Backup archive does not exist: {path}")
    checksum_path = path.with_suffix(path.suffix + ".sha256")
    checksum_status = "not provided"
    if checksum_path.is_file():
        try:
            expected = checksum_path.read_text(encoding="utf-8").split()[0].lower()
        except (OSError, IndexError) as exc:
            raise ValueError(f"Cannot read checksum file: {exc}") from exc
        actual = _sha256(path)
        if expected != actual:
            raise ValueError("SHA-256 checksum mismatch")
        checksum_status = "verified"
    elif require_checksum:
        raise ValueError("A SHA-256 checksum file is required but was not found")

    files_checked = 0
    try:
        with tarfile.open(path, "r:gz") as archive:
            for member in archive:
                if member.isfile():
                    stream = archive.extractfile(member)
                    if stream is None:
                        raise ValueError(f"Cannot read archive member: {member.name}")
                    with stream:
                        while stream.read(1024 * 1024):
                            pass
                    files_checked += 1
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise ValueError(f"Backup archive is invalid or damaged: {exc}") from exc
    return {
        "archive": str(path),
        "valid": True,
        "files_checked": files_checked,
        "checksum": checksum_status,
    }



def docker_report() -> dict[str, object]:
    """Return read-only Docker CLI and container information."""
    try:
        version = subprocess.run(
            ["docker", "version", "--format", "{{.Client.Version}}"],
            check=True, capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        listing = subprocess.run(
            ["docker", "ps", "--all", "--format", "{{.Names}}|{{.Status}}|{{.Image}}"],
            check=True, capture_output=True, text=True, timeout=15,
        ).stdout
    except FileNotFoundError as exc:
        raise ValueError("Docker CLI was not found. Install Docker or add 'docker' to PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Docker command timed out. Check whether the Docker service is responding.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "Docker command failed").strip()
        raise ValueError(f"Docker is unavailable or access was denied: {detail}") from exc

    containers = []
    for line in listing.splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3:
            containers.append({"name": parts[0], "status": parts[1], "image": parts[2]})
    running = sum(1 for item in containers if str(item["status"]).lower().startswith("up "))
    return {
        "Docker client version": version or "unknown",
        "Total containers": len(containers),
        "Running containers": running,
        "Stopped containers": len(containers) - running,
        "Containers": containers,
    }


def dns_lookup(hostname: str) -> dict[str, object]:
    """Resolve a hostname to unique IPv4 and IPv6 addresses."""
    host = hostname.strip()
    if not host or "://" in host or "/" in host or " " in host:
        raise ValueError("Provide a hostname only, without a scheme, path, or spaces")
    try:
        records = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"DNS lookup failed for {host}: {exc}") from exc

    addresses = sorted({record[4][0] for record in records})
    if not addresses:
        raise ValueError(f"No IP addresses were returned for {host}")
    return {
        "hostname": host,
        "address_count": len(addresses),
        "addresses": addresses,
    }




def _validate_network_target(value: str) -> str:
    target = value.strip().rstrip(".")
    if not target or target.startswith("-") or any(ch.isspace() for ch in target) or "://" in target or "/" in target:
        raise ValueError("Provide a hostname or IP address only.")
    return target


def dns_scan(hostname: str) -> dict[str, object]:
    """Query common DNS record types using the local dig utility; no brute force."""
    host = _validate_network_target(hostname)
    dig = shutil.which("dig")
    if not dig:
        raise ValueError("The 'dig' utility is required. Install dnsutils (Termux: pkg install dnsutils).")
    records: dict[str, list[str]] = {}
    for record_type in ("A", "AAAA", "MX", "NS", "TXT", "CAA", "SOA"):
        try:
            result = subprocess.run(
                [dig, "+time=2", "+tries=1", "+noall", "+answer", host, record_type],
                capture_output=True, text=True, timeout=4, check=False,
            )
        except subprocess.TimeoutExpired:
            records[record_type] = ["query timed out"]
            continue
        except OSError as exc:
            raise ValueError(f"Could not run dig: {exc}") from exc
        answers = [line.strip() for line in result.stdout.splitlines() if line.strip() and not line.lstrip().startswith(";")]
        records[record_type] = answers
    return {
        "hostname": host,
        "record_types_checked": list(records),
        "records": records,
        "scope": "Common DNS records only; no subdomain brute force or zone transfer.",
    }


def traceroute_host(hostname: str, max_hops: int = 20, timeout: int = 2) -> dict[str, object]:
    """Run a bounded, one-probe-per-hop traceroute using an installed system utility."""
    host = _validate_network_target(hostname)
    if not isinstance(max_hops, int) or isinstance(max_hops, bool) or not 1 <= max_hops <= 30:
        raise ValueError("Maximum hops must be between 1 and 30.")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 5:
        raise ValueError("Per-hop timeout must be between 1 and 5 seconds.")
    traceroute = shutil.which("traceroute")
    tracepath = shutil.which("tracepath")
    if traceroute:
        command = [traceroute, "-n", "-m", str(max_hops), "-q", "1", "-w", str(timeout), host]
        utility = "traceroute"
    elif tracepath:
        command = [tracepath, "-n", "-m", str(max_hops), host]
        utility = "tracepath"
    else:
        raise ValueError("Install traceroute or iputils-tracepath to use this feature.")
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=max_hops * timeout + 5, check=False)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Traceroute exceeded its maximum execution time.") from exc
    except OSError as exc:
        raise ValueError(f"Could not run {utility}: {exc}") from exc
    output = (result.stdout or result.stderr).strip()
    return {"destination": host, "utility": utility, "return_code": result.returncode,
            "output": output[:20000], "max_hops": max_hops, "scope": "Diagnostic route discovery; intermediate routers may not reply."}


def whois_lookup(query: str, timeout: int = 15) -> dict[str, object]:
    """Query registration data with the local whois client."""
    target = _validate_network_target(query)
    client = shutil.which("whois")
    if not client:
        raise ValueError("The 'whois' utility is required. Install whois on this device.")
    try:
        result = subprocess.run([client, target], capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("WHOIS query timed out.") from exc
    except OSError as exc:
        raise ValueError(f"Could not run whois: {exc}") from exc
    output = (result.stdout or result.stderr).strip()
    if not output:
        raise ValueError("WHOIS returned no registration data.")
    return {"query": target, "return_code": result.returncode, "output": output[:20000],
            "note": "WHOIS queries disclose the queried domain or IP to the selected registry/server."}


def ping_host(hostname: str, count: int = 4, timeout: int = 2) -> dict[str, object]:
    """Send a small, bounded number of ICMP echo requests."""
    host = _validate_network_target(hostname)
    if not isinstance(count, int) or isinstance(count, bool) or not 1 <= count <= 4:
        raise ValueError("Ping count must be between 1 and 4.")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 5:
        raise ValueError("Ping timeout must be between 1 and 5 seconds.")
    client = shutil.which("ping")
    if not client:
        raise ValueError("The ping utility was not found on this device.")
    command = [client, "-c", str(count), "-W", str(timeout), host]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=count * timeout + 3, check=False)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Ping exceeded its maximum execution time.") from exc
    except OSError as exc:
        raise ValueError(f"Could not run ping: {exc}") from exc
    return {"target": host, "reachable": result.returncode == 0,
            "return_code": result.returncode, "output": (result.stdout or result.stderr).strip()[:12000]}


def port_check(hostname: str, port: int, timeout: float = 3.0) -> dict[str, object]:
    """Check one explicitly specified TCP port; this is not a port-range scanner."""
    host = _validate_network_target(hostname)
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535.")
    if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not 0 < timeout <= 5:
        raise ValueError("Timeout must be greater than zero and at most 5 seconds.")
    try:
        with socket.create_connection((host, port), timeout=float(timeout)):
            return {"host": host, "port": port, "open": True, "status": "open"}
    except (OSError, TimeoutError) as exc:
        return {"host": host, "port": port, "open": False, "status": "closed or filtered", "detail": str(exc)}


def reverse_dns(ip_address: str) -> dict[str, object]:
    """Look up the PTR hostname for one IPv4 or IPv6 address."""
    import ipaddress
    value = ip_address.strip()
    try:
        parsed = ipaddress.ip_address(value)
        hostname, aliases, addresses = socket.gethostbyaddr(str(parsed))
    except ValueError as exc:
        raise ValueError("Provide a valid IPv4 or IPv6 address.") from exc
    except socket.herror as exc:
        raise ValueError(f"Reverse DNS lookup failed: {exc}") from exc
    return {"ip_address": str(parsed), "hostname": hostname, "aliases": aliases, "addresses": addresses}


def security_audit() -> dict[str, object]:
    """Collect a read-only Linux security snapshot; this is not a full audit."""
    findings: list[dict[str, str]] = []
    if platform.system() != "Linux":
        return {
            "platform": platform.system(),
            "scope": "Linux-only checks",
            "findings": [{
                "check": "Platform support",
                "status": "unavailable",
                "details": "SSH, firewall, and listening-socket checks are implemented for Linux.",
                "recommendation": "Run this command on a Linux server for these checks.",
            }],
        }

    if shutil.which("sshd"):
        try:
            result = subprocess.run(
                ["sshd", "-T"], check=True, capture_output=True, text=True, timeout=10,
            )
            settings = {}
            for line in result.stdout.splitlines():
                parts = line.split(None, 1)
                if len(parts) == 2 and parts[0] in {"permitrootlogin", "passwordauthentication", "pubkeyauthentication"}:
                    settings[parts[0]] = parts[1].strip().lower()
            for key, safe_value, label, recommendation in [
                ("permitrootlogin", "no", "SSH root login", "Set PermitRootLogin no where operationally appropriate."),
                ("passwordauthentication", "no", "SSH password authentication", "Consider key-based SSH authentication and disable passwords only after testing access."),
            ]:
                value = settings.get(key)
                if value is None:
                    status, details = "unavailable", "Effective setting was not returned by sshd -T."
                elif value == safe_value:
                    status, details = "pass", f"Effective value: {value}."
                else:
                    status, details = "warning", f"Effective value: {value}."
                findings.append({"check": label, "status": status, "details": details, "recommendation": recommendation})
            pubkey = settings.get("pubkeyauthentication")
            findings.append({
                "check": "SSH public-key authentication",
                "status": "pass" if pubkey == "yes" else ("warning" if pubkey == "no" else "unavailable"),
                "details": f"Effective value: {pubkey}." if pubkey else "Effective setting was not returned by sshd -T.",
                "recommendation": "Keep a tested, secure authentication method enabled before changing SSH settings.",
            })
        except (OSError, subprocess.SubprocessError) as exc:
            findings.append({
                "check": "SSH effective configuration",
                "status": "unavailable",
                "details": f"Could not run sshd -T: {exc}",
                "recommendation": "Check that OpenSSH server tools are installed and configuration is valid.",
            })
    else:
        findings.append({
            "check": "SSH effective configuration",
            "status": "unavailable",
            "details": "The sshd command was not found; this may not be an SSH server.",
            "recommendation": "Run on the server hosting SSH to inspect its effective configuration.",
        })

    firewall_checked = False
    if shutil.which("ufw"):
        firewall_checked = True
        try:
            result = subprocess.run(["ufw", "status"], check=False, capture_output=True, text=True, timeout=10)
            output = (result.stdout + result.stderr).strip()
            active = output.lower().startswith("status: active")
            inactive = output.lower().startswith("status: inactive")
            status = "pass" if active else ("warning" if inactive else "unavailable")
            findings.append({
                "check": "UFW firewall",
                "status": status,
                "details": output.splitlines()[0] if output else "No status output.",
                "recommendation": "Review firewall policy and allow only required inbound services; do not enable a firewall remotely without preserving SSH access.",
            })
        except (OSError, subprocess.SubprocessError) as exc:
            findings.append({"check": "UFW firewall", "status": "unavailable", "details": str(exc), "recommendation": "Inspect the firewall using your distribution's supported tools."})
    if not firewall_checked and shutil.which("firewall-cmd"):
        try:
            result = subprocess.run(["firewall-cmd", "--state"], check=False, capture_output=True, text=True, timeout=10)
            active = result.returncode == 0 and result.stdout.strip().lower() == "running"
            findings.append({
                "check": "firewalld",
                "status": "pass" if active else "warning",
                "details": (result.stdout or result.stderr).strip() or "No status output.",
                "recommendation": "Review firewall policy and allow only required inbound services.",
            })
            firewall_checked = True
        except (OSError, subprocess.SubprocessError) as exc:
            findings.append({"check": "firewalld", "status": "unavailable", "details": str(exc), "recommendation": "Inspect the firewall using your distribution's supported tools."})
            firewall_checked = True
    if not firewall_checked:
        findings.append({
            "check": "Host firewall",
            "status": "unavailable",
            "details": "Neither UFW nor firewalld command was found.",
            "recommendation": "Identify the firewall in use and review its active rules.",
        })

    if shutil.which("ss"):
        try:
            result = subprocess.run(
                ["ss", "-lntup"], check=True, capture_output=True, text=True, timeout=10,
            )
            lines = [line for line in result.stdout.splitlines() if line.strip()]
            listeners = lines[1:] if lines else []
            findings.append({
                "check": "Listening TCP/UDP sockets",
                "status": "info",
                "details": f"{len(listeners)} listening socket entries reported. Review bind addresses and services; this output alone does not prove internet exposure.",
                "recommendation": "Disable unnecessary services and restrict required services with firewall rules.",
            })
        except (OSError, subprocess.SubprocessError) as exc:
            findings.append({"check": "Listening TCP/UDP sockets", "status": "unavailable", "details": str(exc), "recommendation": "Install iproute2 tools or inspect listening sockets manually."})
    else:
        findings.append({
            "check": "Listening TCP/UDP sockets",
            "status": "unavailable",
            "details": "The ss command was not found.",
            "recommendation": "Install the iproute2 package on Linux to inspect listening sockets.",
        })

    counts = {state: sum(1 for item in findings if item["status"] == state) for state in ("pass", "warning", "info", "unavailable")}
    return {
        "platform": platform.platform(),
        "scope": "Read-only snapshot; not a complete security audit.",
        "summary": counts,
        "findings": findings,
    }



def disk_report(path: str | os.PathLike[str] = "/", warning_percent: float = 80.0, critical_percent: float = 90.0) -> dict[str, object]:
    """Report filesystem capacity for a directory without modifying it."""
    target = Path(path).expanduser()
    if not target.exists() or not target.is_dir():
        raise ValueError(f"Disk path must be an existing directory: {target}")
    if not (0 < warning_percent < critical_percent <= 100):
        raise ValueError("Thresholds must satisfy 0 < warning-percent < critical-percent <= 100")
    try:
        usage = shutil.disk_usage(target)
    except OSError as exc:
        raise ValueError(f"Cannot inspect disk usage for {target}: {exc}") from exc
    used_percent = (usage.used / usage.total * 100) if usage.total else 0.0
    if used_percent >= critical_percent:
        status = "critical"
    elif used_percent >= warning_percent:
        status = "warning"
    else:
        status = "ok"
    return {
        "path": str(target.resolve()),
        "total_bytes": usage.total,
        "used_bytes": usage.used,
        "free_bytes": usage.free,
        "used_percent": round(used_percent, 2),
        "warning_threshold_percent": warning_percent,
        "critical_threshold_percent": critical_percent,
        "status": status,
        "healthy": status == "ok",
    }



def _parse_proc_meminfo(contents: str) -> dict[str, int]:
    """Parse Linux /proc/meminfo values into bytes."""
    values = {}
    for line in contents.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            values[parts[0].rstrip(":")] = int(parts[1]) * 1024
    total = values.get("MemTotal")
    available = values.get("MemAvailable")
    if available is None:
        available = sum(values.get(key, 0) for key in ("MemFree", "Buffers", "Cached"))
    if total is None or total <= 0:
        raise ValueError("MemTotal was not available in /proc/meminfo")
    return {"total_bytes": total, "available_bytes": min(available, total)}


def _cpu_usage_percent(before: list[int], after: list[int]) -> float:
    """Calculate CPU busy percentage from two /proc/stat aggregate snapshots."""
    if len(before) < 4 or len(after) < 4:
        raise ValueError("Invalid CPU statistics")
    delta = [max(0, end - start) for start, end in zip(before, after)]
    total = sum(delta)
    idle = delta[3] + (delta[4] if len(delta) > 4 else 0)
    if total <= 0:
        return 0.0
    return round(max(0.0, min(100.0, (total - idle) / total * 100)), 2)


def _read_proc_cpu_times() -> list[int]:
    line = Path("/proc/stat").read_text(encoding="ascii").splitlines()[0]
    parts = line.split()
    if not parts or parts[0] != "cpu":
        raise ValueError("Aggregate CPU statistics are unavailable")
    return [int(value) for value in parts[1:]]


def resource_report(interval: float = 1.0) -> dict[str, object]:
    """Return a read-only Linux CPU, memory, and load snapshot."""
    if not (0 < interval <= 10):
        raise ValueError("CPU sampling interval must be greater than 0 and at most 10 seconds")
    if platform.system() != "Linux":
        raise ValueError("Resource monitoring currently supports Linux systems only")
    try:
        before = _read_proc_cpu_times()
        time.sleep(interval)
        after = _read_proc_cpu_times()
        memory = _parse_proc_meminfo(Path("/proc/meminfo").read_text(encoding="ascii"))
    except OSError as exc:
        raise ValueError(f"Unable to read Linux resource statistics: {exc}") from exc
    total = memory["total_bytes"]
    available = memory["available_bytes"]
    used = total - available
    try:
        loads = os.getloadavg()
        load_average = [round(value, 2) for value in loads]
    except (AttributeError, OSError):
        load_average = None
    return {
        "CPU usage percent": _cpu_usage_percent(before, after),
        "CPU sampling interval seconds": interval,
        "Memory total MiB": round(total / (1024 ** 2), 2),
        "Memory used MiB": round(used / (1024 ** 2), 2),
        "Memory available MiB": round(available / (1024 ** 2), 2),
        "Memory used percent": round(used / total * 100, 2),
        "Load average (1, 5, 15 min)": load_average if load_average is not None else "unavailable",
        "CPU cores": os.cpu_count() or "unknown",
    }



def journal_report(lines: int = 50, unit: str | None = None) -> dict[str, object]:
    """Read recent system journal entries without changing system state."""
    if not 1 <= lines <= 5000:
        raise ValueError("Log line count must be between 1 and 5000")
    command = ["journalctl", "--no-pager", "--output=short-iso", "-n", str(lines)]
    if unit:
        value = unit.strip()
        if not value or value.startswith("-") or any(char.isspace() for char in value):
            raise ValueError("Unit must be a non-empty systemd unit name without spaces")
        command.extend(["--unit", value])
    try:
        result = subprocess.run(
            command, check=False, capture_output=True, text=True, timeout=20,
        )
    except FileNotFoundError as exc:
        raise ValueError("journalctl was not found. This command requires systemd journal tools.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Reading the system journal timed out.") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "journalctl failed").strip()
        raise ValueError(f"Could not read system journal: {detail}")
    entries = [line for line in result.stdout.splitlines() if line.strip()]
    return {
        "source": "systemd journal",
        "unit": unit or "all",
        "requested_lines": lines,
        "returned_lines": len(entries),
        "entries": entries,
    }



def compose_report() -> dict[str, object]:
    """List Docker Compose projects using read-only Docker CLI commands."""
    command = ["docker", "compose", "ls", "--all", "--format", "json"]
    try:
        result = subprocess.run(
            command, check=True, capture_output=True, text=True, timeout=20,
        )
    except FileNotFoundError as exc:
        raise ValueError("Docker CLI was not found. Install Docker with the Compose plugin.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Docker Compose listing timed out.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "Docker Compose command failed").strip()
        raise ValueError(f"Could not list Docker Compose projects: {detail}") from exc

    output = result.stdout.strip()
    if not output:
        projects = []
    else:
        try:
            parsed = json.loads(output)
            projects = parsed if isinstance(parsed, list) else [parsed]
        except json.JSONDecodeError:
            projects = []
            for line in output.splitlines():
                try:
                    item = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError("Docker Compose returned output that was not valid JSON.") from exc
                projects.append(item)
    return {
        "source": "Docker Compose",
        "project_count": len(projects),
        "projects": projects,
    }



def docker_stats_report() -> dict[str, object]:
    """Return a one-time, read-only snapshot of running Docker container metrics."""
    command = ["docker", "stats", "--no-stream", "--format", "{{json .}}"]
    try:
        result = subprocess.run(
            command, check=True, capture_output=True, text=True, timeout=25,
        )
    except FileNotFoundError as exc:
        raise ValueError("Docker CLI was not found. Install Docker and add 'docker' to PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Docker stats timed out. Check whether the Docker daemon is responding.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "Docker stats command failed").strip()
        raise ValueError(f"Could not read Docker container statistics: {detail}") from exc

    containers = []
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError("Docker stats returned malformed JSON output.") from exc
        if not isinstance(item, dict):
            raise ValueError("Docker stats returned an unexpected data structure.")
        containers.append({
            "name": item.get("Name", "unknown"),
            "cpu_percent": item.get("CPUPerc", "unavailable"),
            "memory_usage": item.get("MemUsage", "unavailable"),
            "memory_percent": item.get("MemPerc", "unavailable"),
            "network_io": item.get("NetIO", "unavailable"),
            "block_io": item.get("BlockIO", "unavailable"),
            "pids": item.get("PIDs", "unavailable"),
        })
    return {
        "source": "Docker stats",
        "snapshot": "one-time; running containers only",
        "container_count": len(containers),
        "containers": containers,
    }



def deployment_preflight(project_path: str | os.PathLike[str]) -> dict[str, object]:
    """Inspect common deployment files and return a safe, read-only readiness checklist.

    This function never executes project code, reads .env contents, or changes files.
    """
    root = Path(project_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Project path must be an existing directory: {root}")

    known_files = [
        "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
        "compose.yml", "compose.yaml", "requirements.txt", "pyproject.toml",
        "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
        "manage.py", "go.mod", "Cargo.toml", "Gemfile", "index.html",
        ".env", ".env.example", ".env.sample", ".gitignore", "README.md",
    ]
    present = [name for name in known_files if (root / name).is_file()]
    stacks = []
    if (root / "Dockerfile").is_file() or any((root / name).is_file() for name in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml")):
        stacks.append("Docker / Docker Compose")
    if (root / "requirements.txt").is_file() or (root / "pyproject.toml").is_file():
        stacks.append("Python")
    if (root / "package.json").is_file():
        stacks.append("Node.js")
    if (root / "manage.py").is_file():
        stacks.append("Django (likely)")
    if (root / "go.mod").is_file():
        stacks.append("Go")
    if (root / "Cargo.toml").is_file():
        stacks.append("Rust")
    if (root / "Gemfile").is_file():
        stacks.append("Ruby")
    if (root / "index.html").is_file() and not stacks:
        stacks.append("Static website")

    findings = []
    dockerfile = (root / "Dockerfile").is_file()
    compose = any((root / name).is_file() for name in ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml"))
    if dockerfile or compose:
        findings.append({
            "status": "pass",
            "check": "Container configuration",
            "details": "Docker configuration file detected.",
            "recommendation": "Review image versions, exposed ports, health checks, and runtime permissions before deployment.",
        })
    else:
        findings.append({
            "status": "info",
            "check": "Container configuration",
            "details": "No Dockerfile or Compose file was found.",
            "recommendation": "If you want containerized deployment, add a reviewed Dockerfile and Compose configuration.",
        })

    env_exists = (root / ".env").is_file()
    ignore_path = root / ".gitignore"
    ignored_env = False
    if ignore_path.is_file():
        try:
            patterns = [line.strip() for line in ignore_path.read_text(encoding="utf-8").splitlines()]
            ignored_env = any(line in {".env", ".env*", "*.env"} for line in patterns)
        except (OSError, UnicodeError):
            ignored_env = False
    if env_exists and not ignored_env:
        findings.append({
            "status": "warning",
            "check": "Environment secret protection",
            "details": "A .env file exists, but a clear .gitignore rule for environment files was not detected. Its contents were not read.",
            "recommendation": "Add an appropriate .env ignore rule and verify secrets are not committed. Use the VPS secret manager or protected environment variables.",
        })
    elif env_exists:
        findings.append({
            "status": "info",
            "check": "Environment secret protection",
            "details": "A .env file exists and a matching ignore pattern was detected. Its contents were not read.",
            "recommendation": "Confirm the file is not already tracked by Git and never publish its contents.",
        })
    else:
        findings.append({
            "status": "info",
            "check": "Environment configuration",
            "details": "No .env file was detected in the project root.",
            "recommendation": "Document required environment variables in a safe example file; keep real credentials outside source control.",
        })

    if (root / ".env.example").is_file() or (root / ".env.sample").is_file():
        findings.append({
            "status": "pass",
            "check": "Environment template",
            "details": "An environment example/template file was detected.",
            "recommendation": "Ensure it contains placeholder values only, never live credentials.",
        })
    else:
        findings.append({
            "status": "warning",
            "check": "Environment template",
            "details": "No .env.example or .env.sample file was found.",
            "recommendation": "Consider documenting required variable names with safe placeholder values.",
        })

    if (root / "README.md").is_file():
        findings.append({
            "status": "pass",
            "check": "Deployment documentation",
            "details": "README.md was found.",
            "recommendation": "Ensure it documents install, start, health-check, environment, and rollback procedures.",
        })
    else:
        findings.append({
            "status": "warning",
            "check": "Deployment documentation",
            "details": "README.md was not found.",
            "recommendation": "Add deployment and operational instructions before handing the project to a server operator.",
        })

    if not stacks:
        findings.append({
            "status": "warning",
            "check": "Application type",
            "details": "No common application manifest was detected at the project root.",
            "recommendation": "Identify the runtime, install command, start command, listening port, and health endpoint manually.",
        })
    else:
        findings.append({
            "status": "pass",
            "check": "Application type",
            "details": "Detected: " + ", ".join(stacks),
            "recommendation": "Confirm the detected runtime and required version match the target VPS.",
        })

    counts = {state: sum(1 for item in findings if item["status"] == state) for state in ("pass", "warning", "info")}
    return {
        "project_path": str(root),
        "detected_stacks": stacks or ["unknown"],
        "files_detected": present,
        "summary": counts,
        "findings": findings,
        "scope": "Static, read-only preflight. No project code was executed and no files or server settings were changed.",
    }



def ssh_check(
    host: str,
    username: str,
    port: int = 22,
    identity_file: str | os.PathLike[str] | None = None,
    timeout: int = 10,
) -> dict[str, object]:
    """Test SSH access and read basic remote OS information.

    Uses the system OpenSSH client in batch mode, keeps strict host-key checking
    enabled, and executes only the fixed, read-only command 'uname -a'.
    """
    import re

    host = host.strip()
    username = username.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:-]*", host):
        raise ValueError("Host must be a hostname or IP address without spaces or SSH options")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", username):
        raise ValueError("Username contains unsupported characters")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError("SSH port must be between 1 and 65535")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 60:
        raise ValueError("SSH timeout must be between 1 and 60 seconds")

    command = [
        "ssh", "-p", str(port),
        "-o", "BatchMode=yes",
        "-o", f"ConnectTimeout={timeout}",
        "-o", "StrictHostKeyChecking=yes",
        f"{username}@{host}",
        "uname -a",
    ]
    identity_path = None
    if identity_file is not None:
        identity_path = Path(identity_file).expanduser()
        if not identity_path.is_file():
            raise ValueError(f"SSH identity file does not exist: {identity_path}")
        command[1:1] = ["-i", str(identity_path)]

    try:
        result = subprocess.run(
            command, check=True, capture_output=True, text=True,
            timeout=timeout + 5,
        )
    except FileNotFoundError as exc:
        raise ValueError("OpenSSH client was not found. Install it and ensure 'ssh' is on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("SSH connection timed out. Check the host, network, port, and timeout.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "SSH connection failed").strip()
        raise ValueError(f"SSH connection failed: {detail}") from exc

    return {
        "host": host,
        "username": username,
        "port": port,
        "identity_file": str(identity_path) if identity_path else "OpenSSH default identity selection",
        "connected": True,
        "remote_system": result.stdout.strip(),
        "scope": "SSH connectivity test and fixed read-only uname command; no remote changes made.",
    }


def remote_monitor(
    host: str,
    username: str,
    port: int = 22,
    identity_file: str | os.PathLike[str] | None = None,
    timeout: int = 10,
) -> dict[str, object]:
    """Collect a read-only CPU, memory, disk, load, and uptime snapshot over SSH.

    The remote side runs a fixed, base64-encoded Python standard-library script.
    Strict host-key verification and batch authentication are always enabled.
    """
    import base64
    import re

    host = host.strip()
    username = username.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:-]*", host):
        raise ValueError("Host must be a hostname or IP address without spaces or SSH options")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*", username):
        raise ValueError("Username contains unsupported characters")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError("SSH port must be between 1 and 65535")
    if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1 <= timeout <= 60:
        raise ValueError("SSH timeout must be between 1 and 60 seconds")

    remote_script = (
        "import json, os, shutil, time\n"
        "def cpu_times():\n"
        "    parts = open('/proc/stat', encoding='ascii').readline().split()[1:]\n"
        "    values = [int(x) for x in parts]\n"
        "    return sum(values), values[3] + (values[4] if len(values) > 4 else 0)\n"
        "before = cpu_times()\n"
        "time.sleep(1)\n"
        "after = cpu_times()\n"
        "total_delta = max(0, after[0] - before[0])\n"
        "idle_delta = max(0, after[1] - before[1])\n"
        "cpu = round(max(0.0, min(100.0, (total_delta-idle_delta)/total_delta*100)), 2) if total_delta else 0.0\n"
        "mem = {}\n"
        "for line in open('/proc/meminfo', encoding='ascii'):\n"
        "    p = line.split()\n"
        "    if len(p) >= 2 and p[0].rstrip(':') in ('MemTotal','MemAvailable'):\n"
        "        mem[p[0].rstrip(':')] = int(p[1]) * 1024\n"
        "total = mem.get('MemTotal', 0)\n"
        "available = mem.get('MemAvailable', 0)\n"
        "disk = shutil.disk_usage('/')\n"
        "uptime = float(open('/proc/uptime', encoding='ascii').read().split()[0])\n"
        "print(json.dumps({'cpu_percent': cpu, 'cpu_count': os.cpu_count(), 'memory_total_bytes': total, 'memory_available_bytes': available, 'memory_used_percent': round((total-available)/total*100, 2) if total else None, 'disk_total_bytes': disk.total, 'disk_used_bytes': disk.used, 'disk_free_bytes': disk.free, 'disk_used_percent': round(disk.used/disk.total*100, 2) if disk.total else None, 'load_average': list(os.getloadavg()), 'uptime_seconds': int(uptime)}))"
    )
    encoded = base64.b64encode(remote_script.encode("ascii")).decode("ascii")
    remote_command = f"python3 -c \"import base64;exec(base64.b64decode('{encoded}'))\""
    command = [
        "ssh", "-p", str(port),
        "-o", "BatchMode=yes",
        "-o", f"ConnectTimeout={timeout}",
        "-o", "StrictHostKeyChecking=yes",
        f"{username}@{host}",
        remote_command,
    ]
    identity_path = None
    if identity_file is not None:
        identity_path = Path(identity_file).expanduser()
        if not identity_path.is_file():
            raise ValueError(f"SSH identity file does not exist: {identity_path}")
        command[1:1] = ["-i", str(identity_path)]

    try:
        result = subprocess.run(
            command, check=True, capture_output=True, text=True,
            timeout=timeout + 10,
        )
    except FileNotFoundError as exc:
        raise ValueError("OpenSSH client was not found. Install it and ensure 'ssh' is on PATH.") from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Remote monitoring timed out. Check the host, network, port, and timeout.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "SSH remote monitoring failed").strip()
        raise ValueError(f"SSH remote monitoring failed: {detail}") from exc

    try:
        metrics = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("Remote monitoring returned invalid JSON; ensure Python 3 is installed on the VPS.") from exc
    required = {
        "cpu_percent", "cpu_count", "memory_total_bytes", "memory_available_bytes",
        "memory_used_percent", "disk_total_bytes", "disk_used_bytes",
        "disk_free_bytes", "disk_used_percent", "load_average", "uptime_seconds",
    }
    if not isinstance(metrics, dict) or not required.issubset(metrics):
        raise ValueError("Remote monitoring returned incomplete metrics.")
    metrics.update({
        "host": host,
        "username": username,
        "port": port,
        "identity_file": str(identity_path) if identity_path else "OpenSSH default identity selection",
        "connected": True,
        "scope": "One-time read-only Linux metrics snapshot over SSH; no remote settings or files changed.",
    })
    return metrics
