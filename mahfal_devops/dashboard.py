"""Local web dashboard for read-only MAHFAL DevOps diagnostics."""

from __future__ import annotations

import json
import platform
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from .operations import (
    compose_report, deployment_preflight, disk_report, dns_lookup, dns_scan, traceroute_host, whois_lookup, ping_host, port_check, reverse_dns,
    docker_report, docker_stats_report, health_check, journal_report,
    remote_monitor, resource_report, security_audit, ssh_check,
    system_report, verify_backup,
)
from .tls import tls_check


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#0b1220">
<title>MAHFAL DevOps · Control Center</title>
<style>
:root{color-scheme:dark;--bg:#080e19;--panel:#101a2a;--panel2:#142238;--line:#24344b;--muted:#91a2b9;--text:#edf4ff;--blue:#69a9ff;--cyan:#56d6d0;--green:#45d49a;--amber:#f2bd65;--red:#ff7f88;font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 80% -20%,#16345a 0,transparent 42%),var(--bg);color:var(--text);min-height:100vh}
button,input{font:inherit}.shell{display:grid;grid-template-columns:250px minmax(0,1fr);min-height:100vh}
aside{padding:26px 18px;border-right:1px solid var(--line);background:#0a1321d9;position:sticky;top:0;height:100vh}
.brand{display:flex;align-items:center;gap:12px;padding:0 8px 28px}.mark{width:38px;height:38px;border-radius:12px;background:linear-gradient(135deg,#65a8ff,#4bd5c5);display:grid;place-items:center;color:#071321;font-weight:900;font-size:17px;box-shadow:0 8px 25px #4ca9d944}.brand strong{display:block;letter-spacing:.08em;font-size:14px}.brand small{color:var(--muted);font-size:11px}
.nav-label{color:#647791;font-size:10px;font-weight:800;letter-spacing:.15em;padding:18px 10px 8px}.nav a{display:flex;gap:11px;align-items:center;color:#aebdd0;text-decoration:none;padding:11px 12px;border-radius:10px;font-size:13px;margin:3px 0}.nav a:hover,.nav a.active{background:#172941;color:#fff}.nav a.active{box-shadow:inset 2px 0 var(--cyan)}.nav i{font-style:normal;width:18px;text-align:center;color:#8dbaff}
.aside-foot{position:absolute;bottom:22px;left:24px;right:24px;color:#70839c;font-size:11px;line-height:1.6}
main{padding:30px clamp(18px,4vw,48px) 50px;max-width:1600px;width:100%;margin:auto}
.topbar{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:28px}.eyebrow{color:var(--cyan);font-size:10px;font-weight:800;letter-spacing:.18em;text-transform:uppercase}.topbar h1{font-size:clamp(25px,4vw,34px);margin:6px 0 0;letter-spacing:-.04em}.top-actions{display:flex;align-items:center;gap:10px}.pill{border:1px solid var(--line);background:#101c2d;color:#b8c8dc;padding:9px 12px;border-radius:999px;font-size:11px}.live-dot{display:inline-block;width:7px;height:7px;background:var(--green);border-radius:50%;margin-right:7px;box-shadow:0 0 12px #45d49a}
.btn{border:1px solid #31537b;background:#183657;color:#eaf4ff;padding:10px 15px;border-radius:10px;cursor:pointer;font-size:12px;font-weight:700}.btn:hover{background:#214b78}.hero{border:1px solid #294461;border-radius:20px;padding:25px 28px;background:linear-gradient(115deg,#142b46,#112032 58%,#102b31);display:flex;justify-content:space-between;gap:20px;align-items:center;overflow:hidden;position:relative}.hero:after{content:"";position:absolute;width:230px;height:230px;border:1px solid #5aa9d522;border-radius:50%;right:7%;top:-130px;box-shadow:0 0 0 28px #5aa9d510,0 0 0 58px #5aa9d509}.hero h2{font-size:clamp(19px,3vw,27px);margin:8px 0}.hero p{color:#a9bdd2;max-width:680px;font-size:13px;line-height:1.7;margin:0}.hero-tag{position:relative;z-index:1;white-space:nowrap;border:1px solid #3a6a77;background:#153c43;color:#8ee9d7;border-radius:10px;padding:11px 14px;font-size:12px;font-weight:800}
.section-head{display:flex;justify-content:space-between;align-items:end;gap:12px;margin:30px 0 14px}.section-head h2{font-size:16px;margin:0}.section-head p{color:var(--muted);font-size:11px;margin:5px 0 0}.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:13px}.metric,.panel,.feature{background:linear-gradient(160deg,#111e30,#0e1827);border:1px solid var(--line);border-radius:15px;padding:17px;min-width:0}.metric-top{display:flex;justify-content:space-between;color:var(--muted);font-size:11px}.metric-icon{color:var(--blue);font-size:16px}.metric-value{font-size:26px;font-weight:750;letter-spacing:-.04em;margin:13px 0 4px;overflow-wrap:anywhere}.metric-detail{color:#8295ad;font-size:10px;overflow-wrap:anywhere}.bar{height:5px;background:#26374d;border-radius:9px;margin-top:13px;overflow:hidden}.bar span{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--blue),var(--cyan));border-radius:9px}
.content-grid{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(260px,.8fr);gap:14px}.panel h3{font-size:13px;margin:0 0 15px}.status-row{display:flex;justify-content:space-between;gap:15px;padding:11px 0;border-bottom:1px solid #1e2d40;font-size:11px}.status-row:last-child{border:0}.status-row span:first-child{color:#b6c6d9}.status{font-size:10px;font-weight:800;border-radius:20px;padding:4px 8px;white-space:nowrap}.status.ok{color:var(--green);background:#153b34}.status.warn{color:var(--amber);background:#44351e}.status.na{color:#a5b4c8;background:#253349}.status.error{color:var(--red);background:#45252e}
.findings{max-height:280px;overflow:auto}.finding{padding:10px 0;border-bottom:1px solid #1e2d40;font-size:11px;line-height:1.55}.finding strong{display:block;color:#dce8f7;margin-bottom:3px}.muted{color:var(--muted)}
.toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.search{background:#0b1524;border:1px solid var(--line);color:var(--text);border-radius:9px;padding:10px 12px;min-width:min(280px,100%);outline:none;font-size:12px}.search:focus{border-color:#579de3}.filters{display:flex;gap:6px;flex-wrap:wrap}.filter{background:#101c2d;border:1px solid var(--line);color:#9fb0c6;border-radius:20px;padding:7px 10px;font-size:10px;cursor:pointer}.filter.active{background:#1b3a59;color:#d8edff;border-color:#3c719d}
.features{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}.feature{padding:16px;transition:transform .15s,border-color .15s}.feature:hover{transform:translateY(-2px);border-color:#41658a}.feature-head{display:flex;justify-content:space-between;gap:8px;align-items:center}.feature-icon{font-size:17px}.feature h3{font-size:12px;margin:12px 0 6px}.feature p{font-size:10px;color:#91a3ba;line-height:1.55;min-height:31px;margin:0 0 12px}.feature code{display:block;background:#091321;border:1px solid #1e3047;color:#8fded7;padding:8px;border-radius:8px;font-size:10px;white-space:normal;overflow-wrap:anywhere}.tag{font-size:9px;color:#a9c5e4;background:#1b2c42;padding:4px 7px;border-radius:20px;white-space:nowrap}.empty{color:var(--muted);font-size:12px;padding:20px;text-align:center;grid-column:1/-1}
.footer{margin-top:30px;border-top:1px solid var(--line);padding-top:16px;color:#71839b;font-size:10px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
@media(max-width:1050px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.features{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:760px){.shell{display:block}aside{position:relative;height:auto;padding:14px 16px;border-right:0;border-bottom:1px solid var(--line)}.brand{padding:0}.nav{display:flex;overflow:auto;gap:4px;margin-top:13px}.nav-label,.aside-foot{display:none}.nav a{white-space:nowrap;padding:8px 10px}.nav a i{display:none}main{padding:22px 15px 35px}.hero{padding:20px;display:block}.hero-tag{display:inline-block;margin-top:16px}.content-grid{grid-template-columns:1fr}}
@media(max-width:480px){.metrics,.features{grid-template-columns:1fr}.topbar{align-items:flex-start}.top-actions{width:100%;justify-content:space-between}.metric-value{font-size:24px}}
</style>
</head>
<body>
<div class="shell">
<aside>
 <div class="brand"><div class="mark">M</div><div><strong>MAHFAL DEVOPS</strong><small>Infrastructure toolkit</small></div></div>
 <div class="nav-label">WORKSPACE</div>
 <nav class="nav">
  <a class="active" href="#overview"><i>◈</i> Overview</a>
  <a href="#telemetry"><i>⌁</i> Live telemetry</a>
  <a href="#features"><i>▦</i> Feature center</a>
  <a href="#task-runner"><i>▶</i> Task runner</a>
  <a href="#security"><i>⬡</i> Security checks</a>
 </nav>
 <div class="nav-label">PROJECT</div>
 <nav class="nav"><a href="https://github.com/Mahmoudfalalu/mahfal-devops" target="_blank" rel="noreferrer"><i>⌘</i> GitHub repository ↗</a></nav>
 <div class="aside-foot">MAHFAL DevOps · v0.17.0<br>Local read-only control center<br>Built for developers and operators.</div>
</aside>
<main>
 <header class="topbar" id="overview">
  <div><div class="eyebrow">Infrastructure / Control center</div><h1>Operations overview</h1></div>
  <div class="top-actions"><span class="pill"><span class="live-dot"></span>Local dashboard</span><button class="btn" id="refresh" type="button">↻ &nbsp; Refresh data</button></div>
 </header>
 <section class="hero">
  <div><div class="eyebrow">MAHFAL DEVOPS · RELEASE 0.17.0</div><h2>One workspace. Your infrastructure at a glance.</h2><p>Explore your toolkit, review local machine health, and inspect security findings from one clean control center. Metrics refresh automatically every 15 seconds.</p></div>
  <div class="hero-tag">● READ-ONLY MODE</div>
 </section>
 <div class="section-head" id="telemetry"><div><h2>System telemetry</h2><p>Live snapshot from the machine running this dashboard.</p></div><span class="muted" id="updated" aria-live="polite">Connecting…</span></div>
 <section class="metrics" id="metrics">
  <article class="metric"><div class="metric-top">CPU utilization <span class="metric-icon">⌁</span></div><div class="metric-value">—</div><div class="metric-detail">Waiting for data</div></article>
  <article class="metric"><div class="metric-top">Memory usage <span class="metric-icon">▤</span></div><div class="metric-value">—</div><div class="metric-detail">Waiting for data</div></article>
  <article class="metric"><div class="metric-top">Root disk usage <span class="metric-icon">▱</span></div><div class="metric-value">—</div><div class="metric-detail">Waiting for data</div></article>
  <article class="metric"><div class="metric-top">Security checks <span class="metric-icon">⬡</span></div><div class="metric-value">—</div><div class="metric-detail">Waiting for data</div></article>
 </section>
 <div class="section-head" id="security"><div><h2>Health & security</h2><p>Read-only checks and diagnostic findings.</p></div></div>
 <section class="content-grid">
  <article class="panel"><h3>Security check summary</h3><div id="security-summary"><div class="muted">Loading checks…</div></div></article>
  <article class="panel"><h3>Environment details</h3><div id="environment"><div class="muted">Loading environment…</div></div></article>
 </section>

 <div class="section-head" id="task-runner"><div><h2>Task runner</h2><p>Run approved local diagnostics or read-only checks against a VPS over SSH.</p></div></div>
 <section class="panel" id="runner">
  <div class="toolbar">
   <select id="task-action" class="search" aria-label="Choose task">
    <option value="system">System report</option><option value="resources">CPU & memory</option><option value="disk">Disk capacity</option><option value="security">Security snapshot</option><option value="health">Website health check</option><option value="dns">DNS lookup</option><option value="tls">TLS certificate</option><option value="deploy-check">Deployment preflight</option><option value="verify">Verify backup</option><option value="logs">System journal logs</option><option value="docker">Docker diagnostics</option><option value="compose">Docker Compose inventory</option><option value="docker-stats">Docker statistics</option><option value="ssh-check">VPS SSH connection test</option><option value="remote-monitor">VPS remote monitoring</option><option value="dnsscan">DNS record scan</option><option value="traceroute">Traceroute</option><option value="whois">WHOIS lookup</option><option value="ping">Ping</option><option value="port-check">Single TCP port check</option><option value="reverse-dns">Reverse DNS</option>
   </select>
   <input id="task-target" class="search" placeholder="URL, hostname, or local path" aria-label="Task target">
   <input id="task-user" class="search" placeholder="VPS SSH username" aria-label="VPS SSH username">
   <input id="task-port" class="search" type="number" min="1" max="65535" placeholder="SSH port (22)" aria-label="SSH port">
   <input id="task-identity" class="search" placeholder="Optional key file path on this device" aria-label="SSH identity path">
   <button id="run-task" class="btn" type="button">▶ Run task</button>
  </div>
  <p class="muted" style="font-size:11px;line-height:1.6">Only built-in allowlisted tasks can run. No arbitrary shell commands. Network diagnostics are bounded and intended for systems you own or are authorized to assess. VPS tasks use your existing OpenSSH configuration and local key path; keys are never uploaded or stored by the dashboard.</p>
  <div id="task-status" class="status-row" aria-live="polite"><span>Ready</span><span class="status na">IDLE</span></div>
  <pre id="task-result" style="white-space:pre-wrap;overflow-wrap:anywhere;background:#091321;border:1px solid #1e3047;border-radius:10px;padding:14px;color:#b9d8ee;font-size:11px;max-height:360px;overflow:auto">Choose a task and press Run task.</pre>
 </section>
 <div class="section-head"><div><h2>Recent task history</h2><p>Stored in this browser tab only; cleared when the page is closed.</p></div></div>
 <section class="panel" id="task-history"><div class="muted">No tasks run yet.</div></section>

 <div class="section-head" id="features"><div><h2>Feature center</h2><p>Implemented commands available in this release. Some require Linux, OpenSSH, Docker, or a reachable network.</p></div></div>
 <div class="toolbar"><input class="search" id="search" type="search" placeholder="Search features or commands…" aria-label="Search features"><div class="filters" id="filters"></div></div>
 <section class="features" id="feature-list" style="margin-top:14px"></section>
 <footer class="footer"><span>MAHFAL DevOps · Open-source infrastructure toolkit</span><span>Dashboard data is local to this machine. No telemetry is uploaded.</span></footer>
</main>
</div>
<script>
const featureData=[
 {name:'System report',category:'System',icon:'▦',desc:'Operating system, Python, CPU, memory, disk and uptime summary.',cmd:'mahfal system',tag:'Local'},
 {name:'Resource monitor',category:'System',icon:'⌁',desc:'CPU sampling, RAM usage and Linux load averages.',cmd:'mahfal resources',tag:'Linux'},
 {name:'Disk capacity',category:'System',icon:'▱',desc:'Filesystem usage with configurable warning and critical thresholds.',cmd:'mahfal disk',tag:'Local'},
 {name:'Web dashboard',category:'System',icon:'◫',desc:'This responsive local control center with auto-refreshing diagnostics.',cmd:'mahfal dashboard',tag:'Local'},
 {name:'HTTP health check',category:'Network',icon:'↗',desc:'Check an HTTP(S) endpoint status and response time.',cmd:'mahfal health https://example.com',tag:'Network'},
 {name:'Multi-endpoint monitor',category:'Network',icon:'⌘',desc:'Run a one-time batch of URL checks from a JSON configuration.',cmd:'mahfal monitor examples/monitor.json',tag:'Network'},
 {name:'DNS lookup',category:'Network',icon:'⌗',desc:'Resolve hostnames and list IPv4 and IPv6 addresses.',cmd:'mahfal dns example.com',tag:'Network'},
 {name:'DNS record scan',category:'Network',icon:'⌘',desc:'Query A, AAAA, MX, NS, TXT, CAA and SOA records. No brute force.',cmd:'mahfal dnsscan example.com',tag:'dig required'},
 {name:'Traceroute',category:'Network',icon:'⇢',desc:'Show the network hops toward a host with bounded probes.',cmd:'mahfal traceroute example.com',tag:'Network'},
 {name:'WHOIS lookup',category:'Network',icon:'ⓘ',desc:'Inspect public domain or IP registration information.',cmd:'mahfal whois example.com',tag:'whois required'},
 {name:'Ping',category:'Network',icon:'◉',desc:'Send up to four ICMP echo requests to test reachability.',cmd:'mahfal ping example.com',tag:'Network'},
 {name:'TCP port check',category:'Network',icon:'⇥',desc:'Check one specified TCP port; no port-range scanning.',cmd:'mahfal port-check example.com 443',tag:'Single port'},
 {name:'Reverse DNS',category:'Network',icon:'↶',desc:'Look up the PTR hostname for one IPv4 or IPv6 address.',cmd:'mahfal reverse-dns 1.1.1.1',tag:'Network'},
 {name:'TLS inspector',category:'Network',icon:'♧',desc:'Inspect certificate identity, TLS version and expiry date.',cmd:'mahfal tls example.com',tag:'Network'},
 {name:'Security snapshot',category:'Security',icon:'⬡',desc:'Inspect effective SSH settings, firewall status and listening sockets.',cmd:'mahfal security',tag:'Linux'},
 {name:'Journal logs',category:'Security',icon:'≋',desc:'Read recent systemd journal entries and filter by service unit.',cmd:'mahfal logs --lines 100',tag:'systemd'},
 {name:'SSH connection check',category:'VPS',icon:'⇄',desc:'Verify SSH access with batch mode and strict host-key checking.',cmd:'mahfal ssh-check HOST --user USER',tag:'OpenSSH'},
 {name:'Remote VPS monitor',category:'VPS',icon:'◉',desc:'Collect remote CPU, memory, root disk, load and uptime metrics.',cmd:'mahfal remote-monitor HOST --user USER',tag:'OpenSSH'},
 {name:'Deployment preflight',category:'Deploy',icon:'◈',desc:'Inspect project manifests, environment templates and deployment readiness.',cmd:'mahfal deploy-check ./my-app',tag:'Local'},
 {name:'Backup creator',category:'Backup',icon:'▣',desc:'Create a timestamped compressed archive with optional SHA-256 checksum.',cmd:'mahfal backup ./my-app --checksum',tag:'Local'},
 {name:'Backup verifier',category:'Backup',icon:'✓',desc:'Validate a tar.gz archive and optionally require its checksum sidecar.',cmd:'mahfal verify ./backups/archive.tar.gz --require-checksum',tag:'Local'},
 {name:'Docker diagnostics',category:'Containers',icon:'▧',desc:'Inspect Docker client and container state without changing containers.',cmd:'mahfal docker',tag:'Docker'},
 {name:'Compose inventory',category:'Containers',icon:'▤',desc:'List Docker Compose projects and their reported status.',cmd:'mahfal compose',tag:'Docker'},
 {name:'Container statistics',category:'Containers',icon:'▥',desc:'Read one-time CPU, memory, network, block I/O and PID metrics.',cmd:'mahfal docker-stats',tag:'Docker'}
];
const categories=['All','System','Network','Security','VPS','Deploy','Backup','Containers'];
let activeCategory='All';
const $=id=>document.getElementById(id);
function metric(title,value,detail,percent){
 const box=document.createElement('article');box.className='metric';
 const top=document.createElement('div');top.className='metric-top';top.textContent=title;
 const val=document.createElement('div');val.className='metric-value';val.textContent=value;
 const det=document.createElement('div');det.className='metric-detail';det.textContent=detail;
 box.append(top,val,det);
 if(Number.isFinite(percent)){const bar=document.createElement('div');bar.className='bar';const fill=document.createElement('span');fill.style.width=Math.max(0,Math.min(100,percent))+'%';bar.append(fill);box.append(bar)}
 return box;
}
function row(label,value,kind='na'){const el=document.createElement('div');el.className='status-row';const a=document.createElement('span');a.textContent=label;const b=document.createElement('span');b.className='status '+kind;b.textContent=value;el.append(a,b);return el}
function renderFeatures(){
 const q=$('search').value.trim().toLowerCase();const list=$('feature-list');list.replaceChildren();
 const filtered=featureData.filter(f=>(activeCategory==='All'||f.category===activeCategory)&&(!q||(f.name+' '+f.desc+' '+f.cmd+' '+f.category).toLowerCase().includes(q)));
 if(!filtered.length){const empty=document.createElement('div');empty.className='empty';empty.textContent='No matching features. Try another search.';list.append(empty);return}
 for(const f of filtered){const box=document.createElement('article');box.className='feature';const head=document.createElement('div');head.className='feature-head';const icon=document.createElement('span');icon.className='feature-icon';icon.textContent=f.icon;const tag=document.createElement('span');tag.className='tag';tag.textContent=f.tag;head.append(icon,tag);const h=document.createElement('h3');h.textContent=f.name;const p=document.createElement('p');p.textContent=f.desc;const code=document.createElement('code');code.textContent=f.cmd;box.append(head,h,p,code);list.append(box)}
}
function renderFilters(){const box=$('filters');for(const cat of categories){const b=document.createElement('button');b.type='button';b.className='filter'+(cat===activeCategory?' active':'');b.textContent=cat;b.addEventListener('click',()=>{activeCategory=cat;renderFilters();renderFeatures()});box.append(b)}}
async function load(){
 $('updated').textContent='Refreshing…';
 try{
  const response=await fetch('/api/status',{cache:'no-store'});if(!response.ok)throw new Error('HTTP '+response.status);
  const d=await response.json();const cpu=Number(d.resources['CPU usage percent']);const mem=Number(d.resources['Memory used percent']);const disk=Number(d.disk.used_percent);
  const findings=d.security.findings||[];const summary=d.security.summary||{};
  const metrics=$('metrics');metrics.replaceChildren(
   metric('CPU utilization',Number.isFinite(cpu)?cpu.toFixed(1)+'%':'Unavailable','Sampled over '+(d.resources['CPU sampling interval seconds']??'—')+' seconds',cpu),
   metric('Memory usage',Number.isFinite(mem)?mem.toFixed(1)+'%':'Unavailable',(d.resources['Memory used MiB']??'—')+' MiB used · '+(d.resources['Memory total MiB']??'—')+' MiB total',mem),
   metric('Root disk usage',Number.isFinite(disk)?disk.toFixed(1)+'%':'Unavailable',(d.disk.free_bytes??'—')+' bytes free · '+(d.disk.path??'/'),disk),
   metric('Security checks',String(findings.length),String(summary.pass??0)+' pass · '+String(summary.warning??0)+' warning · '+String(summary.unavailable??0)+' unavailable',null)
  );
  const sec=$('security-summary');sec.replaceChildren();
  if(findings.length){for(const f of findings){const kind=f.status==='pass'?'ok':f.status==='warning'?'warn':'na';sec.append(row(f.check,f.status,kind));const detail=document.createElement('div');detail.className='finding muted';detail.textContent=f.details||'';sec.append(detail)}}else{const p=document.createElement('div');p.className='muted';p.textContent=d.security.error||'No security findings returned.';sec.append(p)}
  const env=$('environment');env.replaceChildren();env.append(row('Platform',d.system.platform||'Unknown','na'),row('Python',d.system.python||'Unknown','na'),row('CPU cores',String(d.resources['CPU cores']??'—'),'na'),row('Load average',String(d.resources['Load average']??'Not available'),'na'));
  $('updated').textContent='Updated '+new Date(d.generated_at).toLocaleTimeString();
 }catch(e){$('updated').textContent='Unable to load · '+String(e);$('security-summary').textContent='Status API unavailable.'}
}

const taskHistory=[];
function taskFields(){
 const action=$('task-action').value,target=$('task-target').value.trim(),args={action};
 if(['health','dns','dnsscan','traceroute','whois','ping','port-check','reverse-dns','tls'].includes(action))args.target=target;
 if(action==='port-check')args.port=$('task-port').value?Number($('task-port').value):443;
 if(['deploy-check','verify'].includes(action))args.path=target;
 if(action==='disk')args.path=target||'/';
 if(action==='logs')args.lines=100;
 if(['ssh-check','remote-monitor'].includes(action)){args.host=target;args.username=$('task-user').value.trim();args.port=$('task-port').value?Number($('task-port').value):22;args.identity_file=$('task-identity').value.trim()||null}
 return args;
}
function showTaskResult(data){$('task-result').textContent=JSON.stringify(data,null,2)}
function renderTaskHistory(){
 const box=$('task-history');box.replaceChildren();
 if(!taskHistory.length){const p=document.createElement('div');p.className='muted';p.textContent='No tasks run yet.';box.append(p);return}
 for(const item of taskHistory.slice().reverse()){const line=document.createElement('div');line.className='status-row';const label=document.createElement('span');label.textContent=item.action+' · '+item.time;const status=document.createElement('span');status.className='status '+(item.ok?'ok':'error');status.textContent=item.ok?'SUCCESS':'FAILED';line.append(label,status);box.append(line)}
}
async function runTask(){
 const button=$('run-task');button.disabled=true;button.textContent='Running…';$('task-status').replaceChildren(row('Task running','IN PROGRESS','warn'));showTaskResult({status:'running'});
 const args=taskFields();
 try{const response=await fetch('/api/tasks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(args)});const data=await response.json();if(!response.ok)throw new Error(data.error||('HTTP '+response.status));showTaskResult(data);$('task-status').replaceChildren(row('Task completed','SUCCESS','ok'));taskHistory.push({action:args.action,time:new Date().toLocaleTimeString(),ok:true})}
 catch(e){const error=String(e);showTaskResult({error});$('task-status').replaceChildren(row('Task failed',error,'error'));taskHistory.push({action:args.action,time:new Date().toLocaleTimeString(),ok:false})}
 finally{button.disabled=false;button.textContent='▶ Run task';renderTaskHistory()}
}
$('run-task').addEventListener('click',runTask);

renderFilters();renderFeatures();$('search').addEventListener('input',renderFeatures);$('refresh').addEventListener('click',load);load();setInterval(load,15000);
</script>
</body>
</html>"""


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



def run_dashboard_task(payload: dict[str, Any]) -> dict[str, Any]:
    """Execute one approved diagnostic task; arbitrary commands are never accepted."""
    action = payload.get("action")
    allowed = {"system", "resources", "disk", "security", "health", "dns", "dnsscan", "traceroute", "whois", "ping", "port-check", "reverse-dns", "tls",
               "deploy-check", "verify", "logs", "docker", "compose", "docker-stats",
               "ssh-check", "remote-monitor"}
    if not isinstance(action, str) or action not in allowed:
        raise ValueError("Unsupported task. Choose one of the built-in task types.")

    def required_text(key: str) -> str:
        value = payload.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{key} is required.")
        return value.strip()

    if action == "system": result = system_report()
    elif action == "resources": result = resource_report(1.0)
    elif action == "disk":
        path = payload.get("path", "/")
        if not isinstance(path, str) or not path.strip(): raise ValueError("Disk path must be a non-empty string.")
        result = disk_report(path.strip())
    elif action == "security": result = security_audit()
    elif action == "health": result = health_check(required_text("target"))
    elif action == "dns": result = dns_lookup(required_text("target"))
    elif action == "dnsscan": result = dns_scan(required_text("target"))
    elif action == "traceroute": result = traceroute_host(required_text("target"))
    elif action == "whois": result = whois_lookup(required_text("target"))
    elif action == "ping": result = ping_host(required_text("target"))
    elif action == "port-check":
        port = payload.get("port")
        if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
            raise ValueError("TCP port must be between 1 and 65535.")
        result = port_check(required_text("target"), port)
    elif action == "reverse-dns": result = reverse_dns(required_text("target"))
    elif action == "tls": result = tls_check(required_text("target"))
    elif action == "deploy-check": result = deployment_preflight(required_text("path"))
    elif action == "verify": result = verify_backup(required_text("path"))
    elif action == "logs":
        lines = payload.get("lines", 100)
        if not isinstance(lines, int) or isinstance(lines, bool) or not 1 <= lines <= 5000: raise ValueError("Log lines must be between 1 and 5000.")
        result = journal_report(lines)
    elif action == "docker": result = docker_report()
    elif action == "compose": result = compose_report()
    elif action == "docker-stats": result = docker_stats_report()
    else:
        host, username = required_text("host"), required_text("username")
        port = payload.get("port", 22)
        if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535: raise ValueError("SSH port must be between 1 and 65535.")
        identity = payload.get("identity_file")
        if identity is not None and (not isinstance(identity, str) or len(identity) > 1024): raise ValueError("SSH identity path must be a string no longer than 1024 characters.")
        result = ssh_check(host, username, port=port, identity_file=identity) if action == "ssh-check" else remote_monitor(host, username, port=port, identity_file=identity)
    return result if isinstance(result, dict) else {"output": result}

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


        def do_POST(self) -> None:
            if urlparse(self.path).path != "/api/tasks":
                self.send_error(404, "Not found")
                return
            if self.server.server_address[0] not in {"127.0.0.1", "localhost", "::1"}:
                self._json_response(403, {"error": "Task execution is disabled unless the dashboard is bound to localhost."})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > 16384: raise ValueError("Request body must be between 1 and 16384 bytes.")
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(payload, dict): raise ValueError("Task request must be a JSON object.")
                result = run_dashboard_task(payload)
                self._json_response(200, {"ok": True, "action": payload.get("action"), "result": result})
            except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
                self._json_response(400, {"ok": False, "error": str(exc)})

        def _json_response(self, status: int, data: dict[str, Any]) -> None:
            body = json.dumps(data, default=str).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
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
