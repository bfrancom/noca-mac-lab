# Verify, run and recover

## Existing deployment

Run `python3 scripts/doctor.py` on the Mac. The script compares CLI text with this deployment's observed format and suppresses raw command output. A format change can fail a check. A pass covers the checks below, without proving the origin of the shared directory, all firewall rules or an inference result.

| Failed check | Inspect locally | Expected result |
|---|---|---|
| cli_version | `noca version` | 0.0.2 |
| loopback | `lsof -nP -iTCP:8090 -iTCP:11434 -sTCP:LISTEN` | One intended service per loopback endpoint |
| model_routes | `noca router status` | Local provider for both chat aliases |
| sandbox_link | `noca sandbox list` | Ready regular nemotron-3 linked to noca-work |
| guest_identity | `limactl shell --workdir=/ noca-work -- hostname` | lima-noca-work |
| project_mount | `limactl shell --workdir=/ noca-work -- findmnt -M /workspace` | virtiofs, rw. Cross-check the Lima config's sole project share |
| controllers | `noca vm services status noca-work` | 0.0.2, three ready healthy owned listeners |

## End-to-end smoke test

Choose a fresh task ID each time. These examples use Fish on macOS.

```fish
set lab_id smoke-(uuidgen)
noca task start nemotron-3 --task-id "$lab_id" --query 'Use the terminal to run hostname and findmnt -M /workspace. Return the exact hostname, type and mount options. Do not modify files.'
noca task status nemotron-3 --task-id "$lab_id"
```

If awaiting input, inspect the requested tools and arguments with `noca task feedback --help` and the task status. Use the native TUI or `noca task respond --help` to review each decision. After a response, if still paused, resume the same ID without a new query.

```fish
noca task start nemotron-3 --task-id "$lab_id"
```

For running tasks check status. Do not repeatedly start the same task. Inspect the result locally.

```fish
noca task result nemotron-3 --task-id "$lab_id"
```

Check final success, observed hostname, mount type, return codes and evidence. A command may succeed while the agent fails to finish. Captured task data can include sensitive input and output. To copy **only the diagnostic summary** in Fish use `python3 scripts/doctor.py 2>&1 | tee /dev/tty | pbcopy`.

## Optional trusted-task shortcut

Review `scripts/noca-auto.fish` before sourcing it on the Mac. It persists a Fish function with `funcsave` and refuses to replace an existing function. Skip installation if already available. Watching only reads an existing task. Starting a new task opts into `--approve-tools` for that entire task. This does not change the TUI defaults.

```fish
source ./scripts/noca-auto.fish
noca-auto --help
noca-auto "Use the terminal to run hostname only and report the exact output."
```

Ctrl-C stops local polling. To reconnect use `noca-auto --watch TASK_ID` with the actual ID. Inspect pending approvals or interruptions explicitly. For untrusted inputs keep manual review enabled.

## Panel and working directory

See [workspace and panel](workspace.md) for project selection, diff review, task history, approvals and login recovery. If the TUI shows `executing` but its log says `awaiting_feedback`, inspect the pending request before starting another task. On the reference CLI, `noca status` returned "not implemented". Use the individual checks above.

## Troubleshooting

- **Planning validation.** New steps need unique string IDs like `s1`. Call `propose_plan` with both arrays as in [plan-call](../skills/plan-call/SKILL.md). Put `terminal_use` in the step profile. A bare step submitted as a tool call can produce `invalid_plan` before execution. Check `noca task events nemotron-3 --task-id TASK_ID` locally for the tool name. Never recycle an attempted ID for new work. Reuse requires a completed step with evidence.
- **Termination.** Evidence is an array of current-step observation ID strings. Omit optional facts for simple tasks. An assessment instead uses objects with step_id and observation_id. Require status and reason for every requirement. If a later step lacks observations, it must gather its own evidence. Model validation and retry limits still apply.
- **Ports open but computer unavailable.** Check `limactl shell --workdir=/ noca-work -- systemctl --user status noca-display.service --no-pager` and the user D-Bus socket. Confirm AT-SPI is installed and accessible before starting controllers. Zero desktop applications alone is acceptable. An authenticated readiness response must also report the semantic worker ready. Plain TCP success and an HTTP 401 cannot establish readiness.
- **Registration incomplete.** A previous interrupted enrollment left working processes without the active stage record. Inspect the guest services directory and the registry separately. The known deployment recovered after verifying the actual running version and restoring matching metadata, then rerunning registration. Never invent stage files, expose bearer tokens, kill unrelated processes or keep retrying blindly.
- **SSH authentication after reboot.** Check the guest account lock state and effective Match rule through Lima. Compare cloud-init logs and the VM address. Keep host key verification in place. Do not enable global password login.
- **Recovery.** Preserve the share and record current identifiers before changes. Guest backups are `/etc/cloud/cloud.cfg.before-noca` and `/etc/ssh/sshd_config.before-noca`. Review newer edits before any restoration. Validate sshd with `sshd -t` before reload. Reverting the once marker may relock the account. Sandbox links and login jobs require separate rollback. No automatic teardown is provided.
