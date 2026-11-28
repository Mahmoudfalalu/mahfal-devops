"""Read-only diagnostics, HTTP checks, monitoring, and non-destructive backups."""

import hashlib
import json
import os
import platform
import shutil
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
    request = urllib.request.Request(url, headers={"User-Agent": "MAHFAL-DevOps/0.2.0"})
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
