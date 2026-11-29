"""Command-line interface for MAHFAL DevOps."""

import argparse
import json
import sys

from .operations import remote_monitor, ssh_check, create_backup, disk_report, resource_report, dns_lookup, dns_scan, traceroute_host, whois_lookup, ping_host, port_check, reverse_dns, docker_report, docker_stats_report, deployment_preflight, health_check, journal_report, compose_report, run_monitor, security_audit, system_report, verify_backup
from .tls import tls_check
from .dashboard import run_dashboard
from . import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mahfal", description="Lightweight, safe infrastructure tools.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    ssh = sub.add_parser("ssh-check", help="Test SSH access and read basic remote system information")
    ssh.add_argument("host", help="VPS hostname or IP address")
    ssh.add_argument("--user", required=True, help="SSH username")
    ssh.add_argument("--port", type=int, default=22, help="SSH port (default: 22)")
    ssh.add_argument("--identity", help="Path to a private key file; the key stays on this device")
    ssh.add_argument("--timeout", type=int, default=10, help="Connection timeout in seconds (1-60)")
    remote = sub.add_parser("remote-monitor", help="Collect a read-only Linux metrics snapshot from a VPS over SSH")
    remote.add_argument("host", help="VPS hostname or IP address")
    remote.add_argument("--user", required=True, help="SSH username")
    remote.add_argument("--port", type=int, default=22, help="SSH port (default: 22)")
    remote.add_argument("--identity", help="Path to a private key file; the key stays on this device")
    remote.add_argument("--timeout", type=int, default=10, help="Connection timeout in seconds (1-60)")
    remote.add_argument("--json", action="store_true", dest="json_output", help="Print machine-readable JSON")
    sub.add_parser("system", help="Display a read-only system report")
    dashboard = sub.add_parser("dashboard", help="Start the local read-only web dashboard")
    dashboard.add_argument("--host", default="127.0.0.1", help="Bind address (default: localhost only)")
    dashboard.add_argument("--port", type=int, default=8765, help="TCP port (default: 8765)")
    resources = sub.add_parser("resources", help="Show Linux CPU, memory, and load metrics")
    resources.add_argument("--interval", type=float, default=1.0, help="CPU sampling interval in seconds (0-10)")
    disk = sub.add_parser("disk", help="Check filesystem capacity and usage thresholds")
    disk.add_argument("--path", default="/", help="Existing directory on the filesystem to inspect")
    disk.add_argument("--warning-percent", type=float, default=80.0)
    disk.add_argument("--critical-percent", type=float, default=90.0)
    sub.add_parser("security", help="Run a read-only Linux security snapshot")
    logs = sub.add_parser("logs", help="Read recent systemd journal entries")
    logs.add_argument("--lines", type=int, default=50, help="Number of recent entries (1-5000)")
    logs.add_argument("--unit", help="Filter by a systemd unit, e.g. ssh.service")
    sub.add_parser("docker", help="Display read-only Docker version and container diagnostics")
    sub.add_parser("docker-stats", help="Show one-time read-only resource statistics for running containers")
    sub.add_parser("compose", help="List Docker Compose projects without changing them")
    deploy_check = sub.add_parser("deploy-check", help="Inspect a project for VPS deployment readiness without changing it")
    deploy_check.add_argument("project", help="Path to the application project directory")
    deploy_check.add_argument("--json", action="store_true", dest="json_output", help="Print machine-readable JSON")
    dnsscan = sub.add_parser("dnsscan", help="Inspect common DNS records (no brute force)")
    dnsscan.add_argument("hostname")
    trace = sub.add_parser("traceroute", help="Trace the network route to a host")
    trace.add_argument("hostname")
    trace.add_argument("--max-hops", type=int, default=20)
    trace.add_argument("--timeout", type=int, default=2, help="Timeout per hop in seconds (1-5)")
    whois = sub.add_parser("whois", help="Look up domain or IP registration information")
    whois.add_argument("query")
    ping = sub.add_parser("ping", help="Send up to four ICMP echo requests")
    ping.add_argument("hostname")
    ping.add_argument("--count", type=int, default=4)
    ping.add_argument("--timeout", type=int, default=2)
    port = sub.add_parser("port-check", help="Check one TCP port on a host")
    port.add_argument("hostname")
    port.add_argument("port", type=int)
    port.add_argument("--timeout", type=float, default=3.0)
    reverse = sub.add_parser("reverse-dns", help="Look up the PTR hostname for an IP address")
    reverse.add_argument("ip_address")
    dns = sub.add_parser("dns", help="Resolve a hostname to IPv4 and IPv6 addresses")
    dns.add_argument("hostname", help="Hostname only, e.g. example.com")
    health = sub.add_parser("health", help="Check an HTTP or HTTPS endpoint")
    health.add_argument("url")
    health.add_argument("--timeout", type=float, default=10.0)
    tls = sub.add_parser("tls", help="Inspect an HTTPS server's TLS certificate expiry")
    tls.add_argument("hostname", help="Hostname only, e.g. example.com")
    tls.add_argument("--port", type=int, default=443)
    tls.add_argument("--timeout", type=float, default=5.0)
    tls.add_argument("--warning-days", type=int, default=30, help="Mark certificates below this remaining lifetime as unhealthy")
    monitor = sub.add_parser("monitor", help="Run a one-time set of checks from a JSON file")
    monitor.add_argument("config", help="Path to a monitor JSON configuration")
    monitor.add_argument("--json", action="store_true", dest="json_output", help="Print machine-readable JSON")
    backup = sub.add_parser("backup", help="Create a compressed directory archive")
    backup.add_argument("source")
    backup.add_argument("--output", default="./backups")
    backup.add_argument("--checksum", action="store_true")
    verify = sub.add_parser("verify", help="Verify a backup archive without extracting it")
    verify.add_argument("archive", help="Path to a .tar.gz backup archive")
    verify.add_argument("--require-checksum", action="store_true", help="Fail if its .sha256 sidecar is missing")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "dashboard":
            run_dashboard(args.host, args.port)
            return 0
        elif args.command == "ssh-check":
            result = ssh_check(
                args.host, args.user, port=args.port,
                identity_file=args.identity, timeout=args.timeout,
            )
        elif args.command == "remote-monitor":
            result = remote_monitor(
                args.host, args.user, port=args.port,
                identity_file=args.identity, timeout=args.timeout,
            )
            if args.json_output:
                print(json.dumps(result, indent=2))
                return 0
            print(f"Remote server: {result['username']}@{result['host']}:{result['port']}")
            print(f"CPU usage: {result['cpu_percent']}% ({result['cpu_count']} logical CPUs)")
            print(f"Memory used: {result['memory_used_percent']}%")
            print(f"Disk used (/): {result['disk_used_percent']}%")
            print("Load average (1/5/15 min): " + ", ".join(str(x) for x in result["load_average"]))
            print(f"Uptime: {result['uptime_seconds']} seconds")
            print(f"Scope: {result['scope']}")
            return 0
        elif args.command == "system":
            result = system_report()
        elif args.command == "resources":
            result = resource_report(args.interval)
        elif args.command == "disk":
            result = disk_report(
                args.path,
                warning_percent=args.warning_percent,
                critical_percent=args.critical_percent,
            )
            for key, value in result.items():
                print(f"{key}: {value}")
            return 0 if result["healthy"] else 1
        elif args.command == "security":
            result = security_audit()
        elif args.command == "logs":
            result = journal_report(args.lines, unit=args.unit)
            for entry in result["entries"]:
                print(entry)
            return 0
        elif args.command == "docker":
            result = docker_report()
        elif args.command == "compose":
            result = compose_report()
        elif args.command == "docker-stats":
            result = docker_stats_report()
        elif args.command == "deploy-check":
            result = deployment_preflight(args.project)
            if args.json_output:
                print(json.dumps(result, indent=2))
                return 0
            print(f"Project: {result['project_path']}")
            print(f"Detected: {', '.join(result['detected_stacks'])}")
            print(f"Files: {', '.join(result['files_detected']) or 'none of the common files'}")
            for finding in result["findings"]:
                print(f"\n[{finding['status'].upper()}] {finding['check']}")
                print(f"  {finding['details']}")
                print(f"  Recommendation: {finding['recommendation']}")
            print(f"\nScope: {result['scope']}")
            return 0
        elif args.command == "dnsscan":
            result = dns_scan(args.hostname)
        elif args.command == "traceroute":
            result = traceroute_host(args.hostname, max_hops=args.max_hops, timeout=args.timeout)
        elif args.command == "whois":
            result = whois_lookup(args.query)
        elif args.command == "ping":
            result = ping_host(args.hostname, count=args.count, timeout=args.timeout)
            print(json.dumps(result, indent=2))
            return 0 if result["reachable"] else 1
        elif args.command == "port-check":
            result = port_check(args.hostname, args.port, timeout=args.timeout)
            print(json.dumps(result, indent=2))
            return 0 if result["open"] else 1
        elif args.command == "reverse-dns":
            result = reverse_dns(args.ip_address)
        elif args.command == "dns":
            result = dns_lookup(args.hostname)
        elif args.command == "health":
            result = health_check(args.url, timeout=args.timeout)
            for key, value in result.items():
                print(f"{key}: {value}")
            return 0 if result["healthy"] else 1
        elif args.command == "tls":
            result = tls_check(args.hostname, port=args.port, timeout=args.timeout, warning_days=args.warning_days)
            for key, value in result.items():
                print(f"{key}: {value}")
            return 0 if result["healthy"] else 1
        elif args.command == "monitor":
            results = run_monitor(args.config)
            if args.json_output:
                print(json.dumps(results, indent=2))
            else:
                for item in results:
                    state = "UP" if item["healthy"] else "DOWN"
                    print(f'{state:4} | {item["name"]} | HTTP {item["status"]} | {item["response_ms"]} ms')
            return 0 if all(item["healthy"] for item in results) else 1
        elif args.command == "backup":
            archive, checksum = create_backup(args.source, args.output, args.checksum)
            print(f"Backup created: {archive}")
            if checksum:
                print(f"SHA-256: {checksum}")
            return 0
        elif args.command == "verify":
            result = verify_backup(args.archive, require_checksum=args.require_checksum)
        else:
            parser.error("Unknown command")
            return 2
        for key, value in result.items():
            print(f"{key}: {value}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
