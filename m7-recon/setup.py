#!/usr/bin/env python3
"""
M7 Recon Tool - Auto Setup Script
Run: python3 setup.py
"""
import subprocess, sys, os, time

PACKAGES = [
    "pyyaml", "requests", "colorama",
    "dnspython", "rich", "tqdm"
]

def run(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)

def main():
    print("\033[92m")
    print("███╗   ███╗███████╗  SETUP")
    print("████╗ ████║╚════██║")
    print("██╔████╔██║    ██╔╝  Installing M7 Recon Tool...")
    print("██║╚██╔╝██║   ██╔╝")
    print("██║ ╚═╝ ██║   ██║")
    print("╚═╝     ╚═╝   ╚═╝\033[0m\n")

    pip = "pip3" if run("which pip3").returncode == 0 else "pip"

    for pkg in PACKAGES:
        sys.stdout.write(f"\r  \033[93mInstalling {pkg:<20}\033[0m")
        sys.stdout.flush()
        run(f"{pip} install {pkg} -q --break-system-packages 2>/dev/null || {pip} install {pkg} -q")
        time.sleep(0.2)
        sys.stdout.write(f"\r  \033[92m✔ Installed  {pkg:<20}\033[0m\n")
        sys.stdout.flush()

    for d in ["input", "output", "logs", "modules"]:
        os.makedirs(d, exist_ok=True)

    if not os.path.exists("input/scope.txt"):
        with open("input/scope.txt", "w") as f:
            f.write("# Add your authorized targets below\n# example.com\n")

    print("\n\033[92m✔ Setup complete!\033[0m")
    print("\n\033[96mRun your first scan:\033[0m")
    print("  \033[93mpython3 m7.py -u example.com\033[0m\n")

if __name__ == "__main__":
    main()
