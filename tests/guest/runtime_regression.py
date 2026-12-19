# SPDX-License-Identifier: GPL-3.0-or-later
"""Run in a test guest. No pressure injection or persistent configuration changes."""
import argparse
from pathlib import Path
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument("--rounds", type=int, default=1, choices=range(1, 31))
args = parser.parse_args()
root = Path(__file__).resolve().parent
cases = ("converted_socket", "execsocket", "port_limit", "kqueue_poll_idle",
         "macos_host_stats", "p1_compat", "spawn_inheritance", "parent_exit_events")
failed = []
for n in range(1, args.rounds + 1):
    for name in cases:
        start = time.monotonic()
        try:
            result = subprocess.run([sys.executable, root / (name + ".py")], timeout=30)
            status = result.returncode
        except subprocess.TimeoutExpired:
            status = "TIMEOUT"
        print(f"round={n} {name} status={status} elapsed={time.monotonic()-start:.3f}s", flush=True)
        if status:
            failed.append((n, name, status))
print("Failures:", failed)
sys.exit(bool(failed))
