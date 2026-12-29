"""Offline contract checks. Run with Python 3.11+ from any directory."""
import json
from pathlib import Path
import plistlib
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import tomllib

from doctor import CONFIG, check

ROOT = Path(__file__).resolve().parents[1]


def require(ok, label):
    if not ok:
        raise SystemExit("FAIL " + label)
    print("PASS " + label)


def main():
    if not __debug__:
        raise SystemExit("Disable Python optimization before running tests")
    subprocess.run([sys.executable, "-m", "unittest", "-v"],
                   cwd=ROOT / "examples/denied_logins", check=True)
    for name in ("README.md", "AGENTS.md", "SECURITY.md", "docs/setup.md",
                 "docs/login.md", "docs/verification.md", "docs/operations.md",
                 "docs/workspace.md"):
        p = ROOT / name
        for link in re.findall(r"\]\(([^)]+)\)", p.read_text()):
            if not link.startswith("https://"):
                require((p.parent / link.split("#")[0]).is_file(), f"{name} -> {link}")
    roles = tomllib.loads((ROOT / "config/models.toml").read_text())["models"]
    expect = {"constrained_planner_schema": True, "parallel_tool_calls": False,
              "repair_json_arguments": True}
    require(roles == {"default": expect, "planner": expect}, "both compatibility roles")
    require(CONFIG["project"] == "~/dev" and CONFIG["mount"] == "/workspace"
            and CONFIG["bootstrap_project"] == "~/Projects/noca-dev", "workspace paths")
    for name, kind in [("plan-call", "planning"), ("terminal-plan", "planning"), ("terminal-workflow", "execution")]:
        src = (ROOT / "skills" / name / "SKILL.md").read_text()
        head, body = src.split("\n---\n", 1)
        require("name: " + name in head and "kind: " + kind in head, name)
        examples = [json.loads(line) for line in body.splitlines() if line.startswith("{")]
        if name == "plan-call":
            plan, = examples
            require(set(plan) == {"requirements", "steps"} and plan["requirements"] == ["User request"]
                    and "propose_plan" in head and json.dumps(plan, separators=(",", ":")) in head,
                    "complete planner arguments visible in catalog")
            examples = plan["steps"]
            step, = examples
            require(step["profile"] == "terminal_use" and step["skills"] == ["terminal-workflow"]
                    and step["dependencies"] == [] and step["reuse"] is False and step["description"],
                    "terminal plan step")
        elif kind == "planning":
            step, _ = json.JSONDecoder().raw_decode(head.split("Example step for propose_plan: ", 1)[1])
            examples.append(step)
        require(examples and examples[0]["id"] == "s1", name + " string id")
        if kind == "execution":
            require(set(examples[1]) == {"status", "conclusion", "state", "evidence"}
                    and isinstance(examples[1]["evidence"][0], str)
                    and set(examples[2]["requirements"][0]["evidence"][0]) ==
                    {"step_id", "observation_id"}, "termination and assessment shapes")
    render = runpy.run_path(str(ROOT / "scripts/render-login.py"))["render"]
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "jobs"
        render(Path("/Users/Example & Lab"), dest)
        jobs = {file.stem: plistlib.loads(file.read_bytes()) for file in dest.glob("*.plist")}
        require(len(jobs) == 3 and all(j["RunAtLoad"] for j in jobs.values()), "three jobs")
        require(jobs["local.noca.ollama"]["EnvironmentVariables"]["OLLAMA_HOST"] ==
                CONFIG["ollama"], "loopback inference")
        require(jobs["local.noca.router"]["ProgramArguments"] ==
                ["/Users/Example & Lab/.local/bin/noca", "router", "start", "--foreground"], "router argv")
        body = jobs["local.noca.controllers"]["ProgramArguments"][2]
        require(CONFIG["target"] in body and "noca-dev" not in body, "current controller target")
        subprocess.run(["bash", "-n"], input=body, text=True, check=True)
    # Recorded output shapes, with synthetic PIDs. No contact with the host.
    def fake(*a):
        key = " ".join(a)
        if a[0] == "lsof":
            return "n127.0.0.1:" + a[2].split(":")[1]
        return {"noca version": "noca 0.0.2",
                "noca router status": "Listen: 127.0.0.1:8090\n" + "\n".join(
                    f"{x} local-ollama nemotron-3.5-bolt:e4b-q8_0 chat 600"
                    for x in ["noca/general", "noca/planning"]),
                "noca sandbox list": "nemotron-3 ready regular noca-work false",
                "noca vm services status noca-work": "Version: 0.0.2\n" + "\n".join(
                    f"{k} {v} 123 true true true true -" for k, v in CONFIG["ports"].items()),
                "hostname": "lima-noca-work", "FSTYPE,OPTIONS": "virtiofs rw,relatime",
                "TARGET": "/workspace", "/workspace": ""}[a[-1] if a[0] == "limactl" else key]
    require(check(CONFIG, fake)["ok"], "healthy synthetic target")
    for old, new, key in [("true -", "false -", "controllers"),
                          ("regular noca-work", "regular other", "sandbox_link"),
                          ("rw,relatime", "ro,relatime", "project_mount"),
                          ("n127.", "n0.", "loopback")]:
        verdict = check(CONFIG, lambda *a: fake(*a).replace(old, new))
        require(verdict.get("failed") == key, "reject mismatch in " + key)
    for fixture in ("panel", "edits", "workspace", "terminal_cwd"):
        subprocess.run([sys.executable, "-I", f"tests/{fixture}.py"], cwd=ROOT, check=True)
    if shutil.which("fish"):
        subprocess.run(["fish", "-n", "scripts/noca-auto.fish"], cwd=ROOT, check=True)
        print("PASS Fish parser")
    else:
        print("SKIP native Fish parser (fish unavailable)")
    if shutil.which("jq"):
        subprocess.run([sys.executable, "tests/watcher.py"], cwd=ROOT, check=True)
    else:
        print("SKIP watcher fixtures (jq unavailable)")
    # Linux-only fixtures depend on GNU utilities, Bash, openssl, jq and PyYAML.
    if sys.platform.startswith("linux") and shutil.which("jq") and Path("/usr/bin/openssl").is_file():
        try:
            import yaml  # noqa: F401
        except ImportError:
            print("SKIP installer fixtures (install PyYAML)")
        else:
            subprocess.run([sys.executable, "tests/installer.py"], cwd=ROOT, check=True)
    else:
        print("SKIP Linux installer fixtures")
    subprocess.run(["bash", "-n", "scripts/setup-noca-work.sh"], cwd=ROOT, check=True)
    print("PASS offline checks. Review SKIP lines for untested components.")


if __name__ == "__main__":
    main()
