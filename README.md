# Local NOCA security lab

Run a native NVIDIA Open Computer Agent sandbox against a dedicated Debian VM on an Apple Silicon Mac. Ollama serves both model roles locally. The reference Mac shares **all of `~/dev`** with the guest as writable `/workspace`. New installations start with a dedicated directory. See [workspace and panel](docs/workspace.md) to opt in.

**Already set up?** Start with the two checks below. **New machine?** Read [setup](docs/setup.md). **Coding agent?** Read [AGENTS.md](AGENTS.md) before doing work.

```sh
python3 scripts/check.py
python3 scripts/doctor.py
```

The first command checks the repository offline with Python 3.11 or later. The second runs on the configured Mac and checks the live deployment. Neither starts a model task. See [operations](docs/operations.md) for the end-to-end test.

## How a task runs

```mermaid
flowchart TD
  U["Mac · Fish or NOCA TUI"] --> N["NOCA CLI"]
  N --> G["OpenShell gateway · Colima / Docker"]
  G --> A["Native sandbox · nemotron-3"]
  A --> R["Mac router · loopback 8090"]
  R --> O["Ollama · loopback 11434"]
  A --> C["Debian VM · noca-work · HTTPS controllers"]
  C --> W["/workspace · writable"]
  W <--> P["Mac · ~/dev"]
```

The agent runs in the sandbox. Commands run in the target VM. A change in `/workspace/example` changes `~/dev/example` on this Mac. The old VM named `noca-dev` is stopped and has no role in this setup. No Dockerfile is required for the target.

## Reference lab · updated December 29, 2026

| Component | Observed outcome |
|---|---|
| Mac | Apple Silicon, 24 GB, native NOCA CLI 0.0.2 |
| Agent | Existing regular `nemotron-3` sandbox, Ubuntu 24.04 base, OpenShell v0.1.4. The agent image version was not independently confirmed |
| Model | `nemotron-3.5-bolt:e4b-q8_0` via Ollama, two chat routes, 600-second route timeouts |
| Target | Debian 13 ARM64, Lima VZ, 2 CPUs, 2 GiB RAM, 20 GiB disk, virtiofs |
| Controllers | 0.0.2, computer 8000, browser 8001 and terminal 8002 all owned, live and ready after VM restart |
| Real task | Reported `lima-noca-work` and confirmed a readable and writable mount. Browser and GUI workflows were not exercised end to end |
| Login jobs | Router and Ollama ran under launchd. Controller job exited successfully. A full Mac restart and login remains untested |

[Expected values](config/lab.json) feed diagnostics. Setup scripts and templates intentionally have fixed scope. Changing the JSON alone does not reconfigure the host.

## Start a task

In the optional [tmux panel](docs/workspace.md), press your prefix then **Shift+Y**. Use **e** to review edits to one existing file, **r** to review tool requests, **a** to pre-approve one trusted task or **h** to inspect past results. Press **o** in a report to see the actual output.

Use `noca tui` to review actions, or start a native task from the [runbook](docs/operations.md). The optional Fish function starts tasks with **all tools pre-approved**. Keep it for trusted, bounded work. A prompt cannot enforce filesystem or network isolation.

Read [security boundaries](SECURITY.md) before working with infosec material. [Login jobs](docs/login.md) are optional. [Verification notes](docs/verification.md) distinguish the recorded lab results from the offline checks in this distribution.
# noca-mac-lab
