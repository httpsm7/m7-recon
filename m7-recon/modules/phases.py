"""All reconnaissance phases — M7 Recon Tool v3.0"""

import re, socket, ssl, json, subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from datetime import datetime
from modules.base import Base
import urllib.request, urllib.error


# ══════════════════════════════════════════
# PHASE 1 — Scope Validation
# ══════════════════════════════════════════
class P1Scope(Base):
    phase, name = 1, "Scope Validation"
    _DOM = re.compile(r'^(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$')
    _IP  = re.compile(r'^(\d{1,3}\.){3}\d{1,3}(/\d{1,2})?$')

    def execute(self):
        raw = self.read("scope.txt")
        valid = []
        for e in raw:
            e = e.lower().strip().lstrip('*.')
            if self._DOM.match(e) or self._IP.match(e):
                valid.append(e)
        valid = list(dict.fromkeys(valid))
        self.write("validated.txt", valid)
        self._count = len(valid)


# ══════════════════════════════════════════
# PHASE 2 — Subdomain Enumeration
# ══════════════════════════════════════════
class P2Subdomains(Base):
    phase, name = 2, "Subdomain Enumeration"
    PREFIXES = [
        "www","mail","ftp","smtp","api","dev","staging","test","app","admin",
        "portal","secure","vpn","blog","shop","cdn","static","assets","media",
        "git","jenkins","jira","confluence","beta","demo","sandbox","internal",
        "auth","login","sso","dashboard","panel","console","monitor","status",
        "db","mysql","postgres","redis","elastic","ns1","ns2","mx","mx1",
        "webmail","mobile","m","help","support","docs","files","backup",
        "ops","prod","uat","qa","lab","cloud","k8s","docker","ci","grafana",
    ]

    def execute(self):
        domains = self.read("validated.txt")
        found = set()
        for d in domains:
            found.add(d)
            # Try subfinder if available
            try:
                r = subprocess.run(["subfinder","-d",d,"-silent"],
                    capture_output=True, text=True, timeout=30)
                for line in r.stdout.splitlines():
                    if line.strip(): found.add(line.strip().lower())
            except Exception: pass
            # DNS brute force
            for pfx in self.PREFIXES:
                sub = f"{pfx}.{d}"
                try:
                    socket.setdefaulttimeout(self.cfg['timeouts']['dns'])
                    socket.gethostbyname(sub)
                    found.add(sub)
                except: pass
        result = sorted(found)
        self.write("subdomains.txt", result)
        self._count = len(result)


# ══════════════════════════════════════════
# PHASE 3 — Deduplication & Cleanup
# ══════════════════════════════════════════
class P3Dedup(Base):
    phase, name = 3, "Asset Cleanup"

    def execute(self):
        raw = self.read("subdomains.txt")
        seen, clean = set(), []
        for e in raw:
            e = re.sub(r'^https?://','',e).lower().strip().rstrip('/.')
            if e and e not in seen and not any(c in e for c in '*<> '):
                seen.add(e); clean.append(e)
        clean.sort()
        self.write("hosts.txt", clean)
        self._count = len(clean)


# ══════════════════════════════════════════
# PHASE 4 — DNS Resolution
# ══════════════════════════════════════════
class P4DNS(Base):
    phase, name = 4, "DNS Resolution"

    def execute(self):
        hosts = self.read("hosts.txt")
        lines, ip_map = [], defaultdict(list)
        for h in hosts:
            try:
                socket.setdefaulttimeout(self.cfg['timeouts']['dns'])
                ips = list(set(r[4][0] for r in socket.getaddrinfo(h, None)))
                for ip in ips:
                    lines.append(f"{h}:{ip}")
                    ip_map[ip].append(h)
            except: pass
        self.write("resolved.txt", lines)
        self.write("dns_map.json", {
            "resolved": dict(ip_map),
            "shared_infra": {ip:v for ip,v in ip_map.items() if len(v)>1}
        }, "json")
        self._count = len(lines)


# ══════════════════════════════════════════
# PHASE 5 — Alive Detection
# ══════════════════════════════════════════
class P5Alive(Base):
    phase, name = 5, "Alive Detection"

    def _probe(self, host):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        for scheme in ['https','http']:
            url = f"{scheme}://{host}"
            try:
                req = urllib.request.Request(url, headers={'User-Agent':'M7Recon/3.0'})
                kw = {"timeout": self.cfg['timeouts']['http']}
                if scheme == 'https': kw['context'] = ctx
                with urllib.request.urlopen(req, **kw) as r:
                    return {"url": url, "code": r.status, "len": len(r.read(512))}
            except urllib.error.HTTPError as e:
                return {"url": url, "code": e.code, "len": 0}
            except: pass
        return None

    def execute(self):
        hosts = self.read("hosts.txt")
        alive = []
        with ThreadPoolExecutor(self.cfg['threads']['http']) as ex:
            futs = {ex.submit(self._probe, h): h for h in hosts}
            for f in as_completed(futs):
                r = f.result()
                if r: alive.append(r['url'])
        alive.sort()
        self.write("alive.txt", alive)
        self._count = len(alive)


# ══════════════════════════════════════════
# PHASE 6 — Port Scanning
# ══════════════════════════════════════════
class P6Ports(Base):
    phase, name = 6, "Port Scanning"
    PORTS = [21,22,23,25,53,80,110,143,443,445,993,995,
             3306,3389,5432,5900,6379,8080,8443,8888,
             9200,27017,11211,2375,2376,9090,4848,7001,
             7002,9000,9001,8000,8001,4443,10000,2181]

    def _scan(self, ip, port):
        try:
            s = socket.socket()
            s.settimeout(self.cfg['timeouts']['port'])
            if s.connect_ex((ip, port)) == 0:
                s.close(); return f"{ip}:{port}"
        except: pass
        return None

    def execute(self):
        raw = self.read("resolved.txt")
        ips = list(set(l.split(':')[-1] for l in raw if ':' in l))
        open_ports = []
        with ThreadPoolExecutor(self.cfg['threads']['port']) as ex:
            futs = [ex.submit(self._scan, ip, p) for ip in ips for p in self.PORTS]
            for f in as_completed(futs):
                r = f.result()
                if r: open_ports.append(r)
        open_ports.sort()
        self.write("ports.txt", open_ports)
        self._count = len(open_ports)


# ══════════════════════════════════════════
# PHASE 7 — Service Fingerprinting
# ══════════════════════════════════════════
class P7Services(Base):
    phase, name = 7, "Service Fingerprinting"
    SVC_MAP = {
        21:"FTP",22:"SSH",23:"Telnet",25:"SMTP",53:"DNS",80:"HTTP",
        110:"POP3",143:"IMAP",443:"HTTPS",445:"SMB",3306:"MySQL",
        3389:"RDP",5432:"PostgreSQL",5900:"VNC",6379:"Redis",
        8080:"HTTP-Alt",8443:"HTTPS-Alt",9200:"Elasticsearch",
        27017:"MongoDB",11211:"Memcached",2375:"Docker-API",
        9090:"Prometheus",4848:"GlassFish",7001:"WebLogic"
    }
    HIGH_RISK = {23,3389,5900,2375,6379,27017,11211,9200}
    MED_RISK  = {21,22,3306,5432,4848,7001}

    def _banner(self, ip, port):
        try:
            s = socket.socket()
            s.settimeout(self.cfg['timeouts']['port'])
            s.connect((ip, port))
            b = s.recv(512).decode('utf-8','ignore').strip()
            s.close(); return b[:150]
        except: return ""

    def execute(self):
        lines = self.read("ports.txt")
        svcs = []
        for line in lines:
            parts = line.split(':')
            if len(parts) != 2: continue
            ip, port = parts[0], int(parts[1])
            banner = self._banner(ip, port)
            risk = "HIGH" if port in self.HIGH_RISK else ("MEDIUM" if port in self.MED_RISK else "LOW")
            svcs.append({"ip":ip,"port":port,"service":self.SVC_MAP.get(port,"Unknown"),
                         "banner":banner,"risk":risk})
        self.write("services.json", svcs, "json")
        self._count = len(svcs)


# ══════════════════════════════════════════
# PHASE 8 — HTTP Headers
# ══════════════════════════════════════════
class P8Headers(Base):
    phase, name = 8, "HTTP Headers Analysis"
    REQUIRED = ["strict-transport-security","content-security-policy",
                "x-content-type-options","x-frame-options","referrer-policy"]

    def _fetch(self, url):
        ctx = ssl.create_default_context()
        ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
        try:
            req = urllib.request.Request(url, headers={'User-Agent':'M7Recon/3.0'})
            kw = {"timeout": self.cfg['timeouts']['http']}
            if url.startswith('https'): kw['context'] = ctx
            with urllib.request.urlopen(req, **kw) as r:
                h = {k.lower():v for k,v in dict(r.headers).items()}
                missing = [x for x in self.REQUIRED if x not in h]
                exposed = {k:h[k] for k in ["server","x-powered-by"] if k in h}
                cors = h.get("access-control-allow-origin","")
                return {"url":url,"status":r.status,"headers":h,
                        "missing":missing,"exposed":exposed,"cors":cors}
        except: return None

    def execute(self):
        hosts = self.read("alive.txt")
        results = []
        with ThreadPoolExecutor(self.cfg['threads']['http']) as ex:
            futs = {ex.submit(self._fetch, h): h for h in hosts}
            for f in as_completed(futs):
                r = f.result()
                if r: results.append(r)
        self.write("headers.json", results, "json")
        self._count = len(results)


# ══════════════════════════════════════════
# PHASE 9 — TLS Analysis
# ══════════════════════════════════════════
class P9TLS(Base):
    phase, name = 9, "TLS Analysis"
    WEAK = ["RC4","DES","3DES","NULL","EXPORT","anon","MD5"]

    def _check(self, url):
        if not url.startswith('https://'): return {"url":url,"tls":False,"issues":["HTTP only"]}
        host = url.replace('https://','').split('/')[0]
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
            with socket.create_connection((host,443),timeout=8) as s:
                with ctx.wrap_socket(s, server_hostname=host) as ss:
                    cert = ss.getpeercert()
                    cipher = ss.cipher()
                    proto  = ss.version()
                    expiry_str = cert.get('notAfter','')
                    days = None
                    if expiry_str:
                        try:
                            exp = datetime.strptime(expiry_str,'%b %d %H:%M:%S %Y %Z')
                            days = (exp - datetime.utcnow()).days
                        except: pass
                    issuer = dict(x[0] for x in cert.get('issuer',[])).get('organizationName','?')
                    cipher_name = cipher[0] if cipher else ""
                    issues = []
                    if days is not None and days < 30: issues.append(f"Expires in {days}d")
                    if any(w in cipher_name for w in self.WEAK): issues.append(f"Weak cipher: {cipher_name}")
                    if proto in ['SSLv2','SSLv3','TLSv1','TLSv1.1']: issues.append(f"Old protocol: {proto}")
                    return {"url":url,"tls":True,"proto":proto,"cipher":cipher_name,
                            "issuer":issuer,"days":days,"issues":issues}
        except Exception as e:
            return {"url":url,"tls":False,"issues":[str(e)[:80]]}

    def execute(self):
        hosts = self.read("alive.txt")
        results = [self._check(h) for h in hosts]
        self.write("tls.json", results, "json")
        self._count = len(results)


# ══════════════════════════════════════════
# PHASE 10 — Directory Exposure
# ══════════════════════════════════════════
class P10Dirs(Base):
    phase, name = 10, "Directory Exposure"
    PATHS = [
        "/.git/config","/.env","/.htaccess","/web.config","/robots.txt",
        "/phpinfo.php","/admin","/admin/","/wp-admin","/wp-login.php",
        "/login","/dashboard","/api","/api/v1","/api/v2","/swagger.json",
        "/swagger-ui.html","/openapi.json","/.well-known/security.txt",
        "/backup","/backup.zip","/.DS_Store","/server-status",
        "/actuator","/actuator/health","/actuator/env","/console",
        "/phpmyadmin","/adminer.php","/_debugbar","/v1/api-docs",
        "/config.php","/config.yaml","/settings.py","/db.sql",
    ]

    def _check(self, base, path):
        ctx = ssl.create_default_context()
        ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
        url = base.rstrip('/') + path
        try:
            req = urllib.request.Request(url, headers={'User-Agent':'M7Recon/3.0'})
            kw = {"timeout": self.cfg['timeouts']['http']}
            if url.startswith('https'): kw['context'] = ctx
            with urllib.request.urlopen(req, **kw) as r:
                if r.status < 404: return url
        except urllib.error.HTTPError as e:
            if e.code == 403: return url
        except: pass
        return None

    def execute(self):
        hosts = self.read("alive.txt")
        found = []
        with ThreadPoolExecutor(self.cfg['threads']['http']) as ex:
            futs = [ex.submit(self._check, h, p) for h in hosts for p in self.PATHS]
            for f in as_completed(futs):
                r = f.result()
                if r: found.append(r)
        found.sort()
        self.write("dirs.txt", found)
        self._count = len(found)


# ══════════════════════════════════════════
# PHASE 11 — Findings Aggregation
# ══════════════════════════════════════════
class P11Findings(Base):
    phase, name = 11, "Security Findings"

    def _load(self, f):
        p = self.out / f
        if not p.exists(): return []
        try: return json.loads(p.read_text())
        except: return []

    def execute(self):
        headers = self._load("headers.json")
        tls     = self._load("tls.json")
        svcs    = self._load("services.json")
        dirs_p  = self.out / "dirs.txt"
        dirs    = dirs_p.read_text().splitlines() if dirs_p.exists() else []

        findings = []

        # CORS
        for h in headers:
            if h.get('cors') == '*':
                findings.append({"type":"CORS","severity":"medium","asset":h['url'],
                    "evidence":"ACAO: *","impact":"Cross-origin data exposure",
                    "fix":"Restrict CORS to trusted origins"})

        # Missing headers
        sev = {"strict-transport-security":"high","content-security-policy":"medium",
               "x-content-type-options":"low","x-frame-options":"medium","referrer-policy":"low"}
        for h in headers:
            for m in h.get('missing',[]):
                findings.append({"type":"Missing Header","severity":sev.get(m,"low"),
                    "asset":h['url'],"evidence":f"Missing: {m}",
                    "impact":"Reduced security posture","fix":f"Add {m} header"})

        # Info exposure
        for h in headers:
            for k,v in h.get('exposed',{}).items():
                findings.append({"type":"Info Disclosure","severity":"low",
                    "asset":h['url'],"evidence":f"{k}: {v}",
                    "impact":"Tech stack revealed","fix":f"Remove {k} header"})

        # TLS
        for t in tls:
            for issue in t.get('issues',[]):
                findings.append({"type":"TLS Issue","severity":"high",
                    "asset":t['url'],"evidence":issue,
                    "impact":"Encryption weakness","fix":"Update TLS config"})

        # Dangerous services
        RISKY = {23:("Telnet","critical"),3389:("RDP","high"),5900:("VNC","high"),
                 2375:("Docker API","critical"),6379:("Redis","high"),
                 27017:("MongoDB","high"),9200:("Elasticsearch","high"),11211:("Memcached","medium")}
        for s in svcs:
            if s['port'] in RISKY:
                nm, sv = RISKY[s['port']]
                findings.append({"type":"Exposed Service","severity":sv,
                    "asset":f"{s['ip']}:{s['port']}","evidence":f"{nm} publicly accessible",
                    "impact":f"Unauthenticated {nm} access possible",
                    "fix":f"Restrict {nm} port via firewall"})

        # Exposed dirs
        CRITICAL_PATHS = {".git":"critical",".env":"critical","phpinfo":"high",
                          "actuator/env":"high","phpmyadmin":"high","backup":"high",
                          "swagger":"medium","adminer":"high",".DS_Store":"low"}
        for d in dirs:
            for pat, sv in CRITICAL_PATHS.items():
                if pat in d.lower():
                    findings.append({"type":"Exposed Path","severity":sv,
                        "asset":d,"evidence":f"Path accessible: {pat}",
                        "impact":"Sensitive data/config exposure","fix":"Restrict path access"})
                    break

        # Dedup
        seen, uniq = set(), []
        for f in findings:
            k = (f['type'], f['asset'], f['evidence'])
            if k not in seen: seen.add(k); uniq.append(f)

        self.write("findings.json", uniq, "json")
        self._count = len(uniq)


# ══════════════════════════════════════════
# PHASE 12 — Risk Scoring
# ══════════════════════════════════════════
class P12Risk(Base):
    phase, name = 12, "Risk Scoring"
    BASE = {"critical":9.5,"high":7.5,"medium":5.0,"low":2.5,"info":0.5}
    BOOST = {"Exposed Service":1.2,"TLS Issue":1.1,"Exposed Path":1.0,
             "CORS":0.9,"Missing Header":0.8,"Info Disclosure":0.7}

    def execute(self):
        p = self.out / "findings.json"
        if not p.exists(): return
        findings = json.loads(p.read_text())
        scored = []
        for f in findings:
            score = min(round(
                self.BASE.get(f['severity'],2.5) * self.BOOST.get(f['type'],1.0), 1), 10.0)
            level = "CRITICAL" if score>=9 else "HIGH" if score>=7 else "MEDIUM" if score>=4 else "LOW"
            scored.append({**f, "score": score, "level": level})
        scored.sort(key=lambda x: x['score'], reverse=True)
        self.write("risk.json", scored, "json")
        self._count = len(scored)


# ══════════════════════════════════════════
# PHASE 13 — HTML Report
# ══════════════════════════════════════════
class P13Report(Base):
    phase, name = 13, "Report Generation"

    def _load(self, f, default=[]):
        p = self.out / f
        if not p.exists(): return default
        try: return json.loads(p.read_text())
        except: return default

    def _txt(self, f):
        p = self.out / f
        return p.read_text().splitlines() if p.exists() else []

    def execute(self):
        risk   = self._load("risk.json")
        svcs   = self._load("services.json")
        tls    = self._load("tls.json")
        alive  = self._txt("alive.txt")
        hosts  = self._txt("hosts.txt")

        C = sum(1 for f in risk if f.get('level')=='CRITICAL')
        H = sum(1 for f in risk if f.get('level')=='HIGH')
        M = sum(1 for f in risk if f.get('level')=='MEDIUM')
        L = sum(1 for f in risk if f.get('level')=='LOW')
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def badge(lvl):
            colors = {"CRITICAL":"#ef4444","HIGH":"#f97316","MEDIUM":"#eab308","LOW":"#3b82f6"}
            c = colors.get(lvl,"#6b7280")
            return f'<span class="badge" style="background:{c}">{lvl}</span>'

        rows = ""
        for i,f in enumerate(risk,1):
            rows += f"""<tr>
              <td>{i}</td><td>{badge(f.get('level',''))}</td>
              <td class="score">{f.get('score','')}</td>
              <td>{f.get('type','')}</td>
              <td class="asset">{f.get('asset','')}</td>
              <td>{f.get('evidence','')}</td>
              <td class="fix">{f.get('fix','')}</td>
            </tr>"""

        svc_rows = ""
        for s in svcs[:60]:
            rc = {"HIGH":"#ef4444","MEDIUM":"#f97316","LOW":"#22c55e"}.get(s.get('risk','LOW'),'#6b7280')
            svc_rows += f"""<tr>
              <td>{s.get('ip','')}</td><td>{s.get('port','')}</td>
              <td>{s.get('service','')}</td>
              <td style="color:{rc};font-weight:600">{s.get('risk','')}</td>
            </tr>"""

        tls_rows = ""
        for t in tls[:30]:
            issues = ', '.join(t.get('issues',[])) or '—'
            color = '#ef4444' if t.get('issues') else '#22c55e'
            tls_rows += f"""<tr>
              <td class="asset">{t.get('url','')}</td>
              <td>{t.get('proto','N/A')}</td>
              <td>{t.get('issuer','N/A')}</td>
              <td>{t.get('days','N/A')}</td>
              <td style="color:{color}">{issues}</td>
            </tr>"""

        hosts_html = ''.join(f'<span class="host-chip">{h}</span>' for h in alive[:80])

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>M7 Recon Report</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Syne:wght@400;700;800&display=swap');

:root{{
  --bg:#0a0e1a;--surface:#0f1629;--card:#141d35;--border:#1e2d4a;
  --text:#e2e8f0;--dim:#64748b;--accent:#00d4ff;
  --red:#ef4444;--orange:#f97316;--yellow:#eab308;--blue:#3b82f6;--green:#22c55e;
}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:var(--bg);color:var(--text);font-family:'Syne',sans-serif;min-height:100vh}}
code,pre,.mono{{font-family:'JetBrains Mono',monospace}}

/* Background grid */
body::before{{
  content:'';position:fixed;inset:0;
  background-image:linear-gradient(var(--border) 1px,transparent 1px),
                   linear-gradient(90deg,var(--border) 1px,transparent 1px);
  background-size:40px 40px;opacity:0.3;pointer-events:none;z-index:0;
}}

.wrap{{position:relative;z-index:1;max-width:1280px;margin:0 auto;padding:32px 24px}}

/* HEADER */
.header{{
  background:linear-gradient(135deg,#0d1b3e,#0a0e1a);
  border:1px solid var(--border);border-radius:16px;
  padding:40px;margin-bottom:28px;position:relative;overflow:hidden;
}}
.header::before{{
  content:'';position:absolute;top:-60px;right:-60px;
  width:300px;height:300px;
  background:radial-gradient(circle,rgba(0,212,255,0.08),transparent 70%);
  border-radius:50%;
}}
.header-top{{display:flex;align-items:center;gap:16px;margin-bottom:20px}}
.logo{{
  font-family:'JetBrains Mono',monospace;font-size:28px;font-weight:700;
  color:var(--accent);letter-spacing:-1px;
  text-shadow:0 0 20px rgba(0,212,255,0.5);
}}
.version{{
  background:rgba(0,212,255,0.1);border:1px solid rgba(0,212,255,0.3);
  color:var(--accent);font-size:11px;padding:3px 10px;border-radius:20px;
  font-family:'JetBrains Mono',monospace;
}}
.header h1{{font-size:22px;font-weight:700;margin-bottom:8px}}
.header-meta{{display:flex;gap:24px;flex-wrap:wrap}}
.meta-item{{font-size:12px;color:var(--dim)}}
.meta-item span{{color:var(--text);font-weight:600}}

/* STATS GRID */
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin-bottom:28px}}
.stat{{
  background:var(--card);border:1px solid var(--border);
  border-radius:12px;padding:20px;text-align:center;
  transition:transform 0.2s;
}}
.stat:hover{{transform:translateY(-2px)}}
.stat-num{{font-size:40px;font-weight:800;line-height:1;margin-bottom:6px}}
.stat-label{{font-size:11px;color:var(--dim);text-transform:uppercase;letter-spacing:1px}}
.stat.crit .stat-num{{color:var(--red);text-shadow:0 0 20px rgba(239,68,68,0.4)}}
.stat.high .stat-num{{color:var(--orange);text-shadow:0 0 20px rgba(249,115,22,0.4)}}
.stat.med  .stat-num{{color:var(--yellow);text-shadow:0 0 20px rgba(234,179,8,0.4)}}
.stat.info .stat-num{{color:var(--blue);text-shadow:0 0 20px rgba(59,130,246,0.4)}}

/* SECTIONS */
.section{{
  background:var(--card);border:1px solid var(--border);
  border-radius:12px;padding:24px;margin-bottom:20px;
}}
.section-title{{
  font-size:13px;font-weight:700;text-transform:uppercase;
  letter-spacing:2px;color:var(--accent);margin-bottom:18px;
  display:flex;align-items:center;gap:10px;
}}
.section-title::after{{
  content:'';flex:1;height:1px;background:var(--border);
}}

/* TABLES */
.tbl-wrap{{overflow-x:auto}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th{{
  background:var(--surface);padding:10px 14px;text-align:left;
  font-size:11px;font-weight:700;text-transform:uppercase;
  letter-spacing:1px;color:var(--dim);border-bottom:1px solid var(--border);
}}
td{{padding:10px 14px;border-bottom:1px solid rgba(30,45,74,0.5);vertical-align:top}}
tr:hover td{{background:rgba(255,255,255,0.02)}}
.asset,.fix{{max-width:220px;word-break:break-all;font-family:'JetBrains Mono',monospace;font-size:11px}}
.score{{font-family:'JetBrains Mono',monospace;font-weight:700;color:var(--accent)}}

/* BADGE */
.badge{{
  display:inline-block;padding:2px 8px;border-radius:4px;
  font-size:10px;font-weight:700;font-family:'JetBrains Mono',monospace;
  letter-spacing:0.5px;
}}

/* HOST CHIPS */
.hosts-grid{{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}}
.host-chip{{
  background:var(--surface);border:1px solid var(--border);
  border-radius:6px;padding:4px 10px;font-size:11px;
  font-family:'JetBrains Mono',monospace;color:var(--dim);
}}

/* EXEC SUMMARY */
.exec-box{{
  background:var(--surface);border-left:3px solid var(--accent);
  border-radius:0 8px 8px 0;padding:16px 20px;
  line-height:1.7;font-size:14px;color:#94a3b8;
}}
.exec-box strong{{color:var(--text)}}

/* PRIORITY TABLE */
.priority-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}}
.priority-card{{
  background:var(--surface);border:1px solid var(--border);
  border-radius:8px;padding:14px 16px;
}}
.priority-card .p-title{{font-weight:700;font-size:13px;margin-bottom:4px}}
.priority-card .p-time{{font-size:11px;color:var(--dim);margin-bottom:8px}}
.priority-card .p-desc{{font-size:12px;color:#94a3b8;line-height:1.5}}

/* FOOTER */
.footer{{
  text-align:center;color:var(--dim);font-size:11px;
  padding:24px;margin-top:16px;
  font-family:'JetBrains Mono',monospace;
}}

@media(max-width:768px){{
  .stats{{grid-template-columns:repeat(2,1fr)}}
  .priority-grid{{grid-template-columns:1fr}}
}}
</style>
</head>
<body>
<div class="wrap">

<!-- HEADER -->
<div class="header">
  <div class="header-top">
    <div class="logo">M7</div>
    <span class="version">v3.0</span>
  </div>
  <h1>Security Reconnaissance Report</h1>
  <div class="header-meta">
    <div class="meta-item">Generated <span>{now}</span></div>
    <div class="meta-item">Total Assets <span>{len(hosts)}</span></div>
    <div class="meta-item">Alive Hosts <span>{len(alive)}</span></div>
    <div class="meta-item">Total Findings <span>{len(risk)}</span></div>
    <div class="meta-item" style="color:#ef4444">⚠ CONFIDENTIAL — Authorized Use Only</div>
  </div>
</div>

<!-- STATS -->
<div class="stats">
  <div class="stat crit"><div class="stat-num">{C}</div><div class="stat-label">Critical</div></div>
  <div class="stat high"><div class="stat-num">{H}</div><div class="stat-label">High</div></div>
  <div class="stat med"> <div class="stat-num">{M}</div><div class="stat-label">Medium</div></div>
  <div class="stat info"><div class="stat-num">{L}</div><div class="stat-label">Low</div></div>
</div>

<!-- EXEC SUMMARY -->
<div class="section">
  <div class="section-title">Executive Summary</div>
  <div class="exec-box">
    Assessment discovered <strong>{len(hosts)} subdomains</strong> with
    <strong>{len(alive)} live hosts</strong>.
    Total <strong>{len(risk)} security findings</strong> identified —
    <strong style="color:#ef4444">{C} Critical</strong>,
    <strong style="color:#f97316">{H} High</strong>,
    <strong style="color:#eab308">{M} Medium</strong>,
    <strong style="color:#3b82f6">{L} Low</strong>.
    {'<strong style="color:#ef4444"> ⚠ Immediate remediation required for critical findings.</strong>' if C > 0 else ''}
  </div>
</div>

<!-- FINDINGS -->
<div class="section">
  <div class="section-title">All Findings — Sorted by Risk Score</div>
  <div class="tbl-wrap">
  <table>
    <thead><tr>
      <th>#</th><th>Risk</th><th>Score</th><th>Type</th>
      <th>Asset</th><th>Evidence</th><th>Remediation</th>
    </tr></thead>
    <tbody>
      {rows if rows else '<tr><td colspan="7" style="text-align:center;color:#64748b;padding:30px">No findings recorded</td></tr>'}
    </tbody>
  </table>
  </div>
</div>

<!-- SERVICES -->
<div class="section">
  <div class="section-title">Exposed Services</div>
  <div class="tbl-wrap">
  <table>
    <thead><tr><th>IP</th><th>Port</th><th>Service</th><th>Risk</th></tr></thead>
    <tbody>
      {svc_rows if svc_rows else '<tr><td colspan="4" style="text-align:center;color:#64748b;padding:20px">No data</td></tr>'}
    </tbody>
  </table>
  </div>
</div>

<!-- TLS -->
<div class="section">
  <div class="section-title">TLS Configuration</div>
  <div class="tbl-wrap">
  <table>
    <thead><tr><th>URL</th><th>Protocol</th><th>Issuer</th><th>Days Left</th><th>Issues</th></tr></thead>
    <tbody>
      {tls_rows if tls_rows else '<tr><td colspan="5" style="text-align:center;color:#64748b;padding:20px">No data</td></tr>'}
    </tbody>
  </table>
  </div>
</div>

<!-- ALIVE HOSTS -->
<div class="section">
  <div class="section-title">Discovered Live Hosts ({len(alive)})</div>
  <div class="hosts-grid">{hosts_html}</div>
</div>

<!-- REMEDIATION -->
<div class="section">
  <div class="section-title">Remediation Priority Guide</div>
  <div class="priority-grid">
    <div class="priority-card">
      <div class="p-title" style="color:#ef4444">🔴 Critical — {C} findings</div>
      <div class="p-time">Remediate within 24–48 hours</div>
      <div class="p-desc">Immediately restrict exposed services (Docker, Redis, MongoDB), rotate all credentials, patch critical vulnerabilities.</div>
    </div>
    <div class="priority-card">
      <div class="p-title" style="color:#f97316">🟠 High — {H} findings</div>
      <div class="p-time">Remediate within 7 days</div>
      <div class="p-desc">Fix TLS misconfigs, restrict dangerous ports via firewall, fix authentication issues.</div>
    </div>
    <div class="priority-card">
      <div class="p-title" style="color:#eab308">🟡 Medium — {M} findings</div>
      <div class="p-time">Remediate within 30 days</div>
      <div class="p-desc">Add CORS policies, implement missing security headers, restrict directory access.</div>
    </div>
    <div class="priority-card">
      <div class="p-title" style="color:#3b82f6">🔵 Low — {L} findings</div>
      <div class="p-time">Remediate within 90 days</div>
      <div class="p-desc">Remove server/tech banners, clean up information disclosure headers.</div>
    </div>
  </div>
</div>

<div class="footer">
  M7 RECON TOOL v3.0 &nbsp;·&nbsp; {now} &nbsp;·&nbsp;
  CONFIDENTIAL — FOR AUTHORIZED USE ONLY
</div>

</div>
</body>
</html>"""

        report_path = self.out / "report.html"
        report_path.write_text(html)
        self._count = len(risk)
