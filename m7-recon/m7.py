#!/usr/bin/env python3
"""
╔╦╗ ███████╗   RECON TOOL v3.0
 ║║ ╚════██║   Author : httpsm7
 ║║      ██╔╝   Usage  : python3 m7.py -u target.com
╔╩╦╗    ██╔╝
╚═╝    ██║
       ╚═╝
"""

import sys, os, time, argparse, shutil, threading, subprocess, json
from datetime import datetime
from pathlib import Path

# ───────────────────────────────────────────────────
# COLOR ENGINE
# ───────────────────────────────────────────────────
class C:
    R  = '\033[91m'   # Red
    G  = '\033[92m'   # Green
    Y  = '\033[93m'   # Yellow
    B  = '\033[94m'   # Blue
    M  = '\033[95m'   # Magenta
    CY = '\033[96m'   # Cyan
    W  = '\033[97m'   # White
    BO = '\033[1m'    # Bold
    DM = '\033[2m'    # Dim
    RS = '\033[0m'    # Reset
    UL = '\033[4m'    # Underline

    @classmethod
    def off(cls):
        for attr in ['R','G','Y','B','M','CY','W','BO','DM','RS','UL']:
            setattr(cls, attr, '')


# ───────────────────────────────────────────────────
# TERMINAL UTILS
# ───────────────────────────────────────────────────
def cols():
    return min(shutil.get_terminal_size(fallback=(80,24)).columns, 100)

def clr():
    os.system('cls' if os.name == 'nt' else 'clear')

def nl(n=1):
    print('\n' * (n-1))

# ───────────────────────────────────────────────────
# ANIMATION PRIMITIVES
# ───────────────────────────────────────────────────

def type_print(text: str, speed: float = 0.022, color: str = '', end='\n'):
    """Typewriter effect — keyboard typing animation."""
    for ch in text:
        sys.stdout.write(f"{color}{ch}{C.RS}")
        sys.stdout.flush()
        time.sleep(speed)
    sys.stdout.write(end)
    sys.stdout.flush()

def type_line(text: str, speed: float = 0.015, color: str = C.W, prefix: str = '  '):
    type_print(f"{prefix}{text}", speed=speed, color=color)

def blink_print(text: str, times: int = 3, color: str = C.CY):
    for _ in range(times):
        sys.stdout.write(f'\r{color}{text}{C.RS}')
        sys.stdout.flush(); time.sleep(0.25)
        sys.stdout.write(f'\r{" "*len(text)}')
        sys.stdout.flush(); time.sleep(0.15)
    sys.stdout.write(f'\r{color}{text}{C.RS}\n')
    sys.stdout.flush()

def glitch(text: str, rounds: int = 8, color: str = C.G):
    """Matrix glitch effect on text."""
    import random
    gc = '!#$%^&@?><[]{}~|01'
    chars = list(text)
    for i in range(rounds):
        g = [random.choice(gc) if c not in (' ',':','.') and random.random()<0.35 else c for c in chars]
        sys.stdout.write(f'\r  {color}{"".join(g)}{C.RS}')
        sys.stdout.flush()
        time.sleep(0.055)
    sys.stdout.write(f'\r  {color}{text}{C.RS}\n')
    sys.stdout.flush()

def progress_bar(label: str, total_time: float = 1.6, width: int = 35, color: str = C.CY):
    """Smooth animated progress bar."""
    steps = width * 2
    for i in range(steps + 1):
        pct = int((i / steps) * 100)
        filled = int((i / steps) * width)
        bar = f"{'█' * filled}{'░' * (width - filled)}"
        sys.stdout.write(
            f'\r  {C.DM}{label:<26}{C.RS} '
            f'[{color}{bar}{C.RS}] '
            f'{C.Y}{pct:>3}%{C.RS}'
        )
        sys.stdout.flush()
        time.sleep(total_time / steps)
    print()

def spinner(label: str, stop_evt: threading.Event, ok_msg='done'):
    """Spinner for async tasks."""
    frames = '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
    i = 0
    while not stop_evt.is_set():
        sys.stdout.write(f'\r  {C.CY}{frames[i%len(frames)]}{C.RS}  {label}  ')
        sys.stdout.flush()
        time.sleep(0.1)
        i += 1
    sys.stdout.write(f'\r  {C.G}✔{C.RS}  {label}  {C.DM}{ok_msg}{C.RS}\n')
    sys.stdout.flush()

def scan_reveal(items: list, delay: float = 0.12):
    """Reveal items one by one like scanner output."""
    for item in items:
        type_line(item, speed=0.008, color=C.DM)
        time.sleep(delay)

def matrix_burst(lines: int = 5):
    """Quick matrix rain burst."""
    import random
    w = min(cols(), 90)
    chars = '01アイウエオカキクケコサシスセソタテツネ'
    for _ in range(lines):
        row = ''.join(random.choice(chars) if random.random() > 0.65 else ' ' for _ in range(w))
        sys.stdout.write(f'{C.G}{C.DM}{row}{C.RS}\n')
        sys.stdout.flush()
        time.sleep(0.04)

def divider(char='─', color=C.DM):
    w = min(cols() - 4, 72)
    print(f'  {color}{char*w}{C.RS}')

def section_header(title: str, icon: str = '▸'):
    nl()
    divider('─')
    type_print(f'  {icon} {title}', speed=0.012, color=C.CY + C.BO)
    divider('─')


# ───────────────────────────────────────────────────
# BANNER
# ───────────────────────────────────────────────────
LOGO_LINES = [
    f"{C.G}{C.BO}  ███╗   ███╗███████╗{C.RS}",
    f"{C.G}{C.BO}  ████╗ ████║╚════██║{C.RS}",
    f"{C.G}{C.BO}  ██╔████╔██║    ██╔╝{C.RS}  {C.W}RECON TOOL{C.RS} {C.DM}v3.0{C.RS}",
    f"{C.G}{C.BO}  ██║╚██╔╝██║   ██╔╝ {C.RS}  {C.DM}by httpsm7{C.RS}",
    f"{C.G}{C.BO}  ██║ ╚═╝ ██║   ██║  {C.RS}  {C.CY}github.com/httpsm7{C.RS}",
    f"{C.G}{C.BO}  ╚═╝     ╚═╝   ╚═╝  {C.RS}",
]

def show_banner():
    clr()
    matrix_burst(4)
    nl()
    for line in LOGO_LINES:
        print(line)
        time.sleep(0.06)
    nl()
    divider('═', C.G)
    info = [
        f"  {C.DM}Purpose{C.RS}  {C.Y}Authorized Security Reconnaissance Only{C.RS}",
        f"  {C.DM}Platform{C.RS} Python 3.x — Linux / macOS / Windows",
        f"  {C.DM}Output{C.RS}   HTML Report + JSON data files",
    ]
    for line in info:
        print(line)
        time.sleep(0.07)
    divider('═', C.G)
    nl()


# ───────────────────────────────────────────────────
# INSTALL COMMAND
# ───────────────────────────────────────────────────
PKGS = [
    ("pyyaml",    "Config file parser"),
    ("requests",  "HTTP requests library"),
    ("colorama",  "Windows color support"),
    ("dnspython", "Advanced DNS resolution"),
    ("rich",      "Terminal rich output"),
    ("tqdm",      "Progress bars"),
]

def cmd_install():
    show_banner()
    section_header("INSTALLING M7 RECON TOOL", "⚡")
    nl()

    # System checks
    type_line("Checking environment...", color=C.Y)
    nl()
    checks = [
        ("Python 3.x",   True,                          "python3 --version"),
        ("pip",          shutil.which('pip3') or shutil.which('pip'), "package manager"),
        ("git",          shutil.which('git'),            "version control"),
        ("Terminal",     True,                           "interactive shell"),
    ]
    for label, ok, desc in checks:
        icon = f"{C.G}[✔]{C.RS}" if ok else f"{C.R}[✗]{C.RS}"
        state = f"{C.G}READY{C.RS}" if ok else f"{C.R}MISSING{C.RS}"
        type_line(f"{icon}  {label:<20} {state}  {C.DM}{desc}{C.RS}", speed=0.005)
        time.sleep(0.18)

    nl()
    type_line("Installing packages...", color=C.Y)
    nl()

    pip = 'pip3' if shutil.which('pip3') else 'pip'
    failed = []

    for pkg, desc in PKGS:
        stop = threading.Event()
        t = threading.Thread(target=spinner, args=(f"  {pkg:<12} {C.DM}{desc}{C.RS}", stop, "✓"))
        t.start()
        try:
            r = subprocess.run(
                [pip, 'install', pkg, '-q', '--break-system-packages'],
                capture_output=True, timeout=90
            )
            if r.returncode != 0:
                subprocess.run([pip,'install',pkg,'-q'], capture_output=True, timeout=90)
        except Exception as e:
            failed.append(pkg)
        time.sleep(0.5)
        stop.set()
        t.join()

    nl()
    type_line("Setting up project structure...", color=C.Y)
    nl()
    dirs = ['input','output','logs','modules']
    for d in dirs:
        os.makedirs(d, exist_ok=True)
        type_line(f"{C.G}✔{C.RS}  Created  /{d}", speed=0.008)
        time.sleep(0.12)

    # Write requirements.txt
    with open('requirements.txt','w') as f:
        f.write('\n'.join(p for p,_ in PKGS))

    # Create default scope.txt
    if not os.path.exists('input/scope.txt'):
        with open('input/scope.txt','w') as f:
            f.write("# Add authorized targets below (one per line)\n# example.com\n")

    nl()
    progress_bar("Finalizing", total_time=1.0, color=C.M)
    nl()

    if failed:
        type_line(f"{C.Y}⚠  Some packages failed: {', '.join(failed)}{C.RS}", speed=0.01)
        type_line(f"{C.DM}  Try: sudo pip install {' '.join(failed)}{C.RS}", speed=0.01)
    else:
        glitch("M7 RECON TOOL — INSTALLATION COMPLETE ✔", color=C.G)

    nl()
    divider()
    type_line("Quick Start Commands:", color=C.CY)
    nl()
    cmds = [
        ("Full scan",      "python3 m7.py -u example.com"),
        ("Single phase",   "python3 m7.py -u example.com -p 5"),
        ("Show help",      "python3 m7.py --help"),
        ("List phases",    "python3 m7.py --list"),
    ]
    for label, cmd in cmds:
        type_print(f"  {C.DM}{label:<16}{C.RS}  {C.Y}{cmd}{C.RS}", speed=0.006)
        time.sleep(0.1)
    nl()


# ───────────────────────────────────────────────────
# SCAN ENGINE
# ───────────────────────────────────────────────────
PHASES_META = [
    (1,  "Scope Validation",      "Validating target domain/IP format",        0.6),
    (2,  "Subdomain Enumeration", "DNS brute force — discovering subdomains",   4.0),
    (3,  "Asset Cleanup",         "Deduplicating & normalizing assets",         0.5),
    (4,  "DNS Resolution",        "Resolving IPs — mapping infrastructure",     2.0),
    (5,  "Alive Detection",       "HTTP/HTTPS probing all discovered hosts",    3.5),
    (6,  "Port Scanning",         "Checking 35+ common exposed ports",          3.0),
    (7,  "Service Fingerprinting","Banner grabbing, service identification",    2.0),
    (8,  "HTTP Headers Analysis", "Security headers, CORS, info disclosure",    2.5),
    (9,  "TLS Analysis",          "Certificate, cipher strength, expiry",       1.5),
    (10, "Directory Exposure",    "Checking 30+ sensitive paths",               2.5),
    (11, "Security Findings",     "Aggregating findings from all phases",       0.8),
    (12, "Risk Scoring",          "CVSS-like scoring all findings",             0.5),
    (13, "Report Generation",     "Building final HTML intelligence report",    0.8),
]

def load_cfg():
    try:
        import yaml
        with open('config.yaml') as f:
            return yaml.safe_load(f)
    except:
        return {
            "paths": {"output_dir":"./output","log_dir":"./logs","input_dir":"./input"},
            "timeouts": {"http":8,"dns":4,"port":2},
            "threads": {"http":30,"port":100,"dns":50},
        }

def run_phase(num: int, cfg: dict) -> dict:
    """Run a single phase module."""
    try:
        from modules.phases import (
            P1Scope, P2Subdomains, P3Dedup, P4DNS, P5Alive,
            P6Ports, P7Services, P8Headers, P9TLS, P10Dirs,
            P11Findings, P12Risk, P13Report
        )
        MAP = {
            1:P1Scope,2:P2Subdomains,3:P3Dedup,4:P4DNS,5:P5Alive,
            6:P6Ports,7:P7Services,8:P8Headers,9:P9TLS,10:P10Dirs,
            11:P11Findings,12:P12Risk,13:P13Report
        }
        if num not in MAP: return {"status":"skip","records":0}
        mod = MAP[num](cfg)
        return mod.run()
    except Exception as e:
        return {"status":"error","records":0,"err":str(e)}

def print_phase_start(num, name, desc):
    nl()
    tag = f"{C.G}[{num:02d}/{len(PHASES_META):02d}]{C.RS}"
    type_print(f"  {tag} {C.W}{C.BO}{name}{C.RS}", speed=0.012)
    type_print(f"       {C.DM}↳ {desc}{C.RS}", speed=0.008)

def print_phase_result(result: dict, bar_time: float):
    status = result.get('status','?')
    records = result.get('records', 0)

    if status == 'ok':
        progress_bar("  Executing", total_time=bar_time, color=C.G)
        type_line(f"{C.G}✔{C.RS}  Complete — {C.DM}{records} records found{C.RS}", speed=0.007)
    elif status == 'skip':
        type_line(f"{C.Y}⊘{C.RS}  Skipped — {C.DM}input file not available yet{C.RS}", speed=0.007)
    else:
        err = result.get('err','unknown error')
        type_line(f"{C.R}✗{C.RS}  Error — {C.DM}{err[:60]}{C.RS}", speed=0.007)

def scan_target(target: str, phase_only: int = None, output_dir: str = './output', resume: bool = False):
    show_banner()

    # Safety warning
    type_print(
        f"  {C.Y}[!]{C.RS} {C.W}Authorized targets only — Unauthorized scanning is illegal{C.RS}",
        speed=0.015
    )
    nl()

    # Target display
    divider('═', C.G)
    type_line(f"TARGET   {C.CY}{target}{C.RS}", speed=0.02, color=C.W)
    type_line(f"OUTPUT   {C.DM}{output_dir}{C.RS}", speed=0.015, color=C.W)
    type_line(f"STARTED  {C.DM}{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{C.RS}", speed=0.012, color=C.W)
    if phase_only:
        type_line(f"MODE     {C.Y}Single Phase — Phase {phase_only}{C.RS}", speed=0.012, color=C.W)
    else:
        type_line(f"MODE     {C.G}Full Scan — {len(PHASES_META)} Phases{C.RS}", speed=0.012, color=C.W)
    divider('═', C.G)

    # Write target to scope
    os.makedirs('input', exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)
    with open('input/scope.txt','w') as f:
        f.write(f"{target}\n")

    cfg = load_cfg()
    cfg['paths']['output_dir'] = output_dir

    # Load state for resume
    state_file = Path(output_dir) / 'state.json'
    done_phases = set()
    if resume and state_file.exists():
        try:
            done_phases = set(json.loads(state_file.read_text()).get('done',[]))
            type_line(f"{C.Y}↩{C.RS}  Resuming — {len(done_phases)} phases already complete", speed=0.01)
        except: pass

    phases_to_run = PHASES_META if not phase_only else [p for p in PHASES_META if p[0]==phase_only]

    t_start = time.time()
    results = []

    # Countdown before start
    nl()
    for i in range(3, 0, -1):
        sys.stdout.write(f'\r  {C.Y}Starting scan in {i}...{C.RS}')
        sys.stdout.flush()
        time.sleep(0.7)
    sys.stdout.write(f'\r  {C.G}Scan started!{C.RS}         \n')
    sys.stdout.flush()

    for num, name, desc, bar_time in phases_to_run:
        if resume and num in done_phases:
            type_line(f"{C.DM}[{num:02d}] {name} — already complete, skipping{C.RS}", speed=0.005)
            continue

        print_phase_start(num, name, desc)
        result = run_phase(num, cfg)
        print_phase_result(result, bar_time)

        results.append((num, name, result))
        done_phases.add(num)

        # Save state
        state_file.write_text(json.dumps({"done": list(done_phases), "target": target}))

    # ── SUMMARY ──
    elapsed = int(time.time() - t_start)
    nl()
    nl()
    divider('═', C.G)
    glitch(f"SCAN COMPLETE — {target}", color=C.G)
    divider('═', C.G)
    nl()

    ok  = sum(1 for _,_,r in results if r.get('status')=='ok')
    sk  = sum(1 for _,_,r in results if r.get('status')=='skip')
    err = sum(1 for _,_,r in results if r.get('status') not in ['ok','skip'])

    stats = [
        ("Target",    target,                     C.CY),
        ("Duration",  f"{elapsed}s",              C.W),
        ("Completed", f"{ok}/{len(phases_to_run)} phases", C.G),
        ("Skipped",   str(sk),                    C.Y),
        ("Errors",    str(err),                   C.R if err else C.DM),
    ]
    for label, val, color in stats:
        type_print(f"  {C.DM}{label:<12}{C.RS} {color}{val}{C.RS}", speed=0.008)
        time.sleep(0.08)

    nl()
    report = Path(output_dir) / 'report.html'
    if report.exists():
        divider()
        type_line(f"{C.G}✔ Report Ready!{C.RS}", color=C.G, speed=0.015)
        nl()
        type_print(f"  {C.Y}{report.resolve()}{C.RS}", speed=0.012)
        nl()
        type_print(f"  Open: {C.CY}firefox {report}{C.RS}  or  {C.CY}xdg-open {report}{C.RS}", speed=0.010)
    nl()


# ───────────────────────────────────────────────────
# HELP & PHASE LIST
# ───────────────────────────────────────────────────

def cmd_help():
    show_banner()
    section_header("USAGE", "▸")
    type_print(f"  {C.Y}python3 m7.py -u <target>{C.RS}          Full scan", speed=0.008)
    type_print(f"  {C.Y}python3 m7.py -u <target> -p <N>{C.RS}   Specific phase only", speed=0.008)
    type_print(f"  {C.Y}python3 m7.py --install{C.RS}            Install dependencies", speed=0.008)
    type_print(f"  {C.Y}python3 m7.py --list{C.RS}               Show all phases", speed=0.008)

    section_header("OPTIONS", "▸")
    opts = [
        ("-u, --url TARGET",     "Target domain or IP  (e.g. example.com)"),
        ("-p, --phase N",        "Run only phase number N"),
        ("-o, --output DIR",     "Custom output directory  (default: ./output)"),
        ("--resume",             "Resume from last checkpoint"),
        ("--install",            "Auto-install all dependencies"),
        ("--list",               "List all available phases"),
        ("--no-color",           "Disable colored output"),
        ("-h, --help",           "Show this help menu"),
    ]
    for flag, desc in opts:
        type_print(f"  {C.G}{flag:<28}{C.RS} {C.DM}{desc}{C.RS}", speed=0.005)
        time.sleep(0.05)

    section_header("EXAMPLES", "▸")
    examples = [
        ("Full scan",           "python3 m7.py -u example.com"),
        ("Phase 5 only",        "python3 m7.py -u example.com -p 5"),
        ("Custom output",       "python3 m7.py -u example.com -o /tmp/scan"),
        ("Resume scan",         "python3 m7.py -u example.com --resume"),
        ("Install packages",    "python3 m7.py --install"),
        ("No colors",           "python3 m7.py -u example.com --no-color"),
    ]
    for label, cmd in examples:
        type_print(f"  {C.DM}{label:<20}{C.RS} {C.Y}{cmd}{C.RS}", speed=0.005)
        time.sleep(0.05)
    nl()

def cmd_list():
    show_banner()
    section_header("AVAILABLE PHASES", "▸")
    nl()
    for num, name, desc, _ in PHASES_META:
        time.sleep(0.05)
        type_print(
            f"  {C.CY}[{num:02d}]{C.RS}  {C.W}{name:<28}{C.RS}  {C.DM}{desc}{C.RS}",
            speed=0.004
        )
    nl()


# ───────────────────────────────────────────────────
# MAIN
# ───────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('-u','--url',      type=str)
    parser.add_argument('-p','--phase',    type=int)
    parser.add_argument('-o','--output',   type=str, default='./output')
    parser.add_argument('--resume',        action='store_true')
    parser.add_argument('--install',       action='store_true')
    parser.add_argument('--list',          action='store_true')
    parser.add_argument('--no-color',      action='store_true')
    parser.add_argument('-h','--help',     action='store_true')
    args = parser.parse_args()

    if args.no_color:
        C.off()

    if args.install:
        cmd_install(); return

    if args.list:
        cmd_list(); return

    if args.help or not args.url:
        cmd_help(); return

    scan_target(
        target     = args.url,
        phase_only = args.phase,
        output_dir = args.output,
        resume     = args.resume,
    )

if __name__ == '__main__':
    main()
