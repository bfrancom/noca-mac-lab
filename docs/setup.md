# Provision a dedicated lab

Run each block separately from a reviewed checkout on the Mac, outside the shared project. Use the normal login account. If this lab already works, skip provisioning and read [operations](operations.md).

## 1. Verify prerequisites

The reference uses Apple Silicon, a working Docker engine through Colima, Lima 2.3.x with VZ, the NOCA CLI 0.0.2 at `~/.local/bin/noca`, Ollama and Lima under `/opt/homebrew/bin`, jq and Python 3.11+. Fish is optional. Check [NOCA releases](https://github.com/NVIDIA/NOCA/releases/tag/v0.0.2) for the matching darwin/arm64 package, checksums, installation and trust requirements. Follow the official installation procedures for [Lima](https://lima-vm.io/docs/installation/), [Colima](https://github.com/abiosoft/colima) and [Ollama](https://ollama.com/download/mac). No portable host binaries or credentials ship here.

```sh
python3 scripts/check.py
command -v noca limactl ollama jq
noca version
docker info --format '{{.ServerVersion}}'
limactl --version
limactl list
noca vm list
noca sandbox list
```

Check the Docker context before starting services. If this is a new dedicated Mac, start Colima with `colima start` if stopped. A registered VM with the wrong IP or an occupied name needs operator review. Never delete an existing VM or registration as part of this cookbook.

## 2. Configure local inference once

Use a single Ollama server. For a manual first run without an existing service, run in its own terminal.

```sh
env OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 OLLAMA_CONTEXT_LENGTH=16384 OLLAMA_NUM_PARALLEL=1 /opt/homebrew/bin/ollama serve
```

In a second terminal check `ollama list`. If necessary, download the model with `ollama pull nemotron-3.5-bolt:e4b-q8_0`. Model and image downloads require network access. Stop if the tag is unavailable.

Inspect `noca router status` and existing providers and routes. Use the following only for missing entries in a fresh configuration. If a provider or route already exists, compare it with [the baseline](../config/lab.json) instead of adding it again.

```sh
noca router provider create --name local-ollama --type local --base-url http://127.0.0.1:11434
noca router route add --alias noca/general --provider local-ollama --model nemotron-3.5-bolt:e4b-q8_0 --capability chat --timeout 600
noca router route add --alias noca/planning --provider local-ollama --model nemotron-3.5-bolt:e4b-q8_0 --capability chat --timeout 600
```

Start stopped services with `noca router start` and `noca gateway start`. Check `noca router status` and `noca status`. Expect loopback port 8090, both local routes, and a healthy gateway. [Official inference guide](https://docs.nvidia.com/noca/docs/docs/inference).

## 3. Prepare the target

Review [security boundaries](../SECURITY.md) and `scripts/setup-noca-work.sh`. This script assumes a dedicated Debian 13 ARM64 target, passwordless guest sudo, one project share, `bridge100` with host gateway `192.168.64.1` and the `lima0` interface on that private subnet. It rejects other topologies. Confirm the IP is unused by other registered VMs. The bootstrap path is `~/Projects/noca-dev`. For a lab already migrated to `~/dev`, skip this installer. See [workspace and panel](workspace.md) for the separate opt-in migration after login setup. Use an empty dedicated directory on a fresh install. Do not point it at your home folder.

Choose **one** mode. The no-argument mode also makes changes.

| State | Mac command | Effect |
|---|---|---|
| No such Lima VM | `bash scripts/setup-noca-work.sh --create-and-register` | Create the VM, prepare it and enroll it |
| Existing dedicated Lima VM, prepare only | `bash scripts/setup-noca-work.sh` | Start it if needed, test a temporary shared file, install packages, enable linger, set up the user display and check D-Bus and AT-SPI |
| Existing prepared target, approved enrollment | `bash scripts/setup-noca-work.sh --register` | Repeat preparation and verify or add the registration |
| Existing healthy installation | `noca vm services status noca-work` | Inspect only |

The package list is available with `bash scripts/setup-noca-work.sh --print-packages`. Inspect it without starting Lima. Only run one enrollment at a time.

**Enrollment effects.** The script reads the guest SSH host key through Lima and pins it for NOCA. It checks the existing guest password is locked, restricts SSH password use to the specific user and pair of addresses, validates sshd, and reloads it. It preserves completed cloud-init account setup by changing users-groups to once. Later cloud-init changes to users and groups will not be applied automatically while that marker exists. This is specific to this dedicated guest.

A random guest password goes to chpasswd and NOCA over standard input. NOCA stores the login for controller management. The script attempts to relock the account on failure after password creation. Installed packages, trust, backups and partial deployments may remain. A matching existing registration triggers a services start and status check instead of generating a new credential.

**Checkpoint.** Verify `noca vm services status noca-work` shows 0.0.2 and all four boolean columns true on all three rows. Resolve failures using [operations](operations.md) before linking.

## 4. Create or select the sandbox

If absent, run `noca sandbox create --name nemotron-3` after the gateway and router are ready. Use a regular native agent. If unlinked, run `noca sandbox link nemotron-3 noca-work`. If linked elsewhere, stop and confirm the intended switch, preserve the old mapping and finish active tasks before any unlink. Verify using `noca sandbox list`.

Inspect `noca sandbox config view nemotron-3`. Confirm both aliases point at the intended model profile. With an idle compatible agent and approval to replace all saved overrides, apply the [TOML](../config/models.toml) only if needed.

```sh
noca sandbox config set nemotron-3 --file config/models.toml
noca sandbox config view nemotron-3
```

Both effective roles should have constrained planner schema and JSON repair on, parallel tool calls off. If inspection fails check the agent supports model settings and the routes exist. A CLI upgrade alone does not establish the sandbox image version. [Compatibility reference](https://docs.nvidia.com/noca/docs/docs/configuration).

Upload only absent skills. An existing destination will be rejected. Compare it before changing anything.

```sh
noca sandbox skill upload nemotron-3 ./skills/terminal-workflow
noca sandbox skill upload nemotron-3 ./skills/terminal-plan
noca sandbox skill upload nemotron-3 ./skills/plan-call
```

Start a new task for the updated catalog. The planning descriptions cover both the complete `propose_plan` call and the fields within each step. The executor uses `terminal-workflow`. See [NVIDIA's skill instructions](https://docs.nvidia.com/noca/docs/docs/artifacts-and-skills). Finish with the [smoke test](operations.md). Only then consider [login jobs](login.md).
