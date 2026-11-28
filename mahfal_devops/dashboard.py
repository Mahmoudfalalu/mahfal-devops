"""Local web dashboard for read-only MAHFAL DevOps diagnostics."""

from __future__ import annotations

import json
import platform
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from .operations import disk_report, resource_report, security_audit, system_report


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#101827">
<title>MAHFAL DevOps Dashboard</title>
<style>
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#0b1220;color:#e5e7eb}
body{margin:0;padding:24px;max-width:1100px;margin-inline:auto}
header{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
h1{margin:0;font-size:clamp(1.5rem,4vw,2.2rem)}p{color:#9ca3af}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin-top:24px}
article{background:#151f30;border:1px solid #263449;border-radius:14px;padding:18px;min-width:0}
h2{font-size:1rem;margin:0 0 12px;color:#93c5fd}
.value{font-size:1.1rem;overflow-wrap:anywhere}
small{color:#9ca3af}
button{background:#2563eb;color:white;border:0;border-radius:8px;padding:10px 14px;font:inherit}
#updated{font-size:.85rem}
.error{color:#fca5a5}
ul{padding-left:20px}
</style>
</head>
<body>
<header><div><h1>MAHFAL DevOps</h1><p>Read-only server health overview</p></div>
<button id="refresh" type="button">Refresh now</button></header>
<p id="updated" aria-live="polite">Loading status…</p>
<main id="cards" class="grid"></main>
<script>
const cards=document.getElementById('cards');
function card(title,value,detail=''){
 const box=document.createElement('article');
 const h=document.createElement('h2');h.textContent=title;
 const v=document.createElement('div');v.className='value';v.textContent=value;
 box.append(h,v);
 if(detail){const d=document.createElement('small');d.textContent=detail;box.append(d)}
 cards.append(box);
}
async function load(){
 document.getElementById('updated').textContent='Refreshing…';
 try{
  const response=await fetch('/api/status',{cache:'no-store'});
  if(!response.ok)throw new Error('HTTP '+response.status);
  const data=await response.json();cards.replaceChildren();
  card('System',data.system.platform,data.system.python);
  card('CPU usage',data.resources['CPU usage percent']+'%','Sampled over '+data.resources['CPU sampling interval seconds']+' seconds');
  card('Memory',data.resources['Memory used percent']+'% used',data.resources['Memory used MiB']+' MiB used of '+data.resources['Memory total MiB']+' MiB');
  card('Disk',data.disk.used_percent+'% used',data.disk.free_bytes+' bytes free · '+data.disk.path);
  const findings=data.security.findings||[];
  const summary=data.security.summary||{};
  card('Security snapshot',summary.warning+' warning · '+summary.pass+' pass · '+summary.unavailable+' unavailable',findings.length+' read-only checks');
  const list=document.createElement('article');const heading=document.createElement('h2');heading.textContent='Security findings';list.append(heading);
  const ul=document.createElement('ul');
  for(const item of findings){const li=document.createElement('li');li.textContent=item.check+': '+item.status+' — '+item.details;ul.append(li)}
  list.append(ul);cards.append(list);
  document.getElementById('updated').textContent='Last updated: '+new Date(data.generated_at).toLocaleString();
 }catch(error){cards.replaceChildren();card('Dashboard error',String(error));document.getElementById('updated').textContent='Could not load server status.'}
}
document.getElementById('refresh').addEventListener('click',load);
load();setInterval(load,5000);
</script>
</body></html>"""


def dashboard_snapshot() -> dict[str, Any]:
    """Collect a fresh read-only snapshot for the dashboard API."""
    result: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "system": {"platform": platform.platform(), "python": "unknown"},
        "resources": {},
        "disk": {},
        "security": {},
    }
    try:
        result["system"] = system_report()
        result["system"]["platform"] = platform.platform()
        result["system"]["python"] = result["system"].get("Python", "unknown")
    except (OSError, ValueError) as exc:
        result["system"] = {"platform": platform.platform(), "python": "unknown", "error": str(exc)}
    for key, operation in (
        ("resources", lambda: resource_report(0.2)),
        ("disk", lambda: disk_report("/")),
        ("security", security_audit),
    ):
        try:
            result[key] = operation()
        except (OSError, ValueError) as exc:
            result[key] = {"error": str(exc)}
    return result


def create_dashboard_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create a dashboard HTTP server. It performs no state-changing actions."""
    if not host.strip():
        raise ValueError("Dashboard host cannot be empty")
    if not 1 <= port <= 65535:
        raise ValueError("Dashboard port must be between 1 and 65535")

    class DashboardHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            route = urlparse(self.path).path
            if route == "/":
                body = PAGE.encode("utf-8")
                content_type = "text/html; charset=utf-8"
            elif route == "/api/status":
                body = json.dumps(dashboard_snapshot()).encode("utf-8")
                content_type = "application/json; charset=utf-8"
            else:
                self.send_error(404, "Not found")
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            # Keep request logs concise and avoid echoing arbitrary request data.
            return

    return ThreadingHTTPServer((host, port), DashboardHandler)


def run_dashboard(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Run the dashboard until interrupted."""
    server = create_dashboard_server(host, port)
    print(f"MAHFAL DevOps dashboard: http://{host}:{server.server_port}")
    if host not in {"127.0.0.1", "localhost", "::1"}:
        print("WARNING: Dashboard is reachable beyond this device. Use a firewall and secure access controls.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        server.server_close()
