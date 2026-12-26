"""Read only selected lab status. Never print raw CLI output."""
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config/lab.json").read_text())


def run(*args):
    reply = subprocess.run(args, text=True, capture_output=True, timeout=35,
                           stdin=subprocess.DEVNULL, check=True)
    return reply.stdout


def services_ok(text, cfg):
    if not re.search(r"(?m)^Version:\s+" + re.escape(cfg["controllers"]) + r"\s*$", text):
        return False
    for name, port in cfg["ports"].items():
        rows = [row.split() for row in text.splitlines() if row.split()[:1] == [name]]
        if len(rows) != 1 or len(rows[0]) < 7:
            return False
        row = rows[0]
        if row[1] != str(port) or not row[2].isdigit() or row[3:7] != ["true"] * 4:
            return False
    return True


def router_ok(text, cfg):
    rows = [line.split() for line in text.splitlines()]
    return (["Listen:", cfg["router"]] in rows and
            all([alias, cfg["provider"], cfg["model"], "chat", "600"] in rows
                for alias in cfg["routes"]))


def check(cfg, call=run):
    vm, box = cfg["target"], cfg["sandbox"]
    def guest(*args):
        return call("limactl", "shell", "--workdir=/", vm, "--", *args).strip()

    def linked():
        rows = [row.split()[:4] for row in call("noca", "sandbox", "list").splitlines()]
        return [box, "ready", "regular", vm] in rows

    def mount_ok():
        fields = guest("findmnt", "-rn", "-M", cfg["mount"], "-o", "FSTYPE,OPTIONS").split()
        return (len(fields) == 2 and fields[0] == "virtiofs" and "rw" in fields[1].split(",")
                and guest("findmnt", "-rn", "-t", "virtiofs,9p,fuse.sshfs", "-o", "TARGET") == cfg["mount"]
                and guest("test", "-w", cfg["mount"]) == "")

    def listeners():
        for addr in (cfg["router"], cfg["ollama"]):
            info = call("lsof", "-nP", "-iTCP:" + addr.split(":")[1], "-sTCP:LISTEN", "-Fn")
            if {s[1:] for s in info.splitlines() if s.startswith("n")} != {addr}:
                return False
        return True

    checks = [
        ("cli_version", lambda: call("noca", "version").split()[:2] == ["noca", cfg["cli"]]),
        ("loopback", listeners),
        ("model_routes", lambda: router_ok(call("noca", "router", "status"), cfg)),
        ("sandbox_link", linked),
        ("guest_identity", lambda: guest("hostname") == cfg["hostname"]),
        ("project_mount", mount_ok),
        ("controllers", lambda: services_ok(call("noca", "vm", "services", "status", vm), cfg)),
    ]
    passed = []
    for key, test in checks:
        try:
            if not test():
                return {"ok": False, "passed": passed, "failed": key, "reason": "unexpected status"}
        except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
            return {"ok": False, "passed": passed, "failed": key, "reason": type(exc).__name__}
        passed.append(key)
    return {"ok": True, "passed": passed}


if __name__ == "__main__":
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        print(json.dumps({"ok": False, "reason": "requires Apple Silicon macOS"}))
        sys.exit(2)
    report = check(CONFIG)
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["ok"] else 1)
