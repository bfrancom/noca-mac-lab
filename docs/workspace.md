# Mac workspace and tmux panel

Run the commands below on the Mac, as your login user, from a trusted copy outside the shared tree. Use Python 3.11 or newer. These helpers target the NOCA 0.0.2 lab with `nemotron-3` linked to `noca-work`. They do not modify NVIDIA's TUI.

## Pick the right starting point

| Current setup | Next step |
|---|---|
| Already sharing `~/dev` and using the panel | Check the directory, then use the panel. Skip migration and installation |
| Dedicated `~/Projects/noca-dev` share | Keep it for a smaller scope, or explicitly migrate below. The panel expects `~/dev` |
| New Mac | Finish [setup](setup.md), [login jobs](login.md) and the manual checks before migrating |

## Opt in to sharing every project

**All of `~/dev` becomes writable from the VM.** A project selection in a prompt does not restrict the VM. Keep credentials, private evidence and trusted startup scripts elsewhere. Review [security boundaries](../SECURITY.md) first.

Finish active and pending tasks. Check `python3 scripts/doctor.py` and review the single mount in the active Lima configuration. Both local directories must exist as real directories. The helper expects a running VM, its Lima LaunchAgent and a matching VM registry address. It tests a temporary file across the share, backs up the Lima YAML before editing, restarts the VM when switching and checks all three controllers.

```sh
python3 -I scripts/noca-workspace.py --share-dev
```

The mapping changes in place. Files are not copied between the two Mac directories. The reference mapping is `~/dev/demo/index.html` on the Mac and `/workspace/demo/index.html` on the guest. To return to the dedicated directory, finish tasks, run `python3 -I scripts/noca-workspace.py --restore` and stop using the panel for project selection. If a restart or verification fails, inspect Lima status, the printed backup and the current configuration before editing. Only an edit failure while stopped triggers automatic configuration recovery.

## Check the terminal directory

The terminal controller tracks a shared working directory. A relative path once created a second project under the services directory. Use absolute guest paths even after setting the default. The following check reads the controller directory and verifies a writable guest mount. It cannot identify the Mac folder on its own.

```sh
python3 -I scripts/noca-terminal-cwd.py --status
```

With no unfinished tasks, choose the operation you need.

| Argument | Effect |
|---|---|
| `--reset` | Set the live controller directory to `/workspace` after a manual service restart |
| `--install` | Set it now and add a reset after controllers start at the next login. Requires the existing controller LaunchAgent |
| `--install --verify-auto` | Also start one tool-preapproved task requesting only `pwd -P`. Check both its output and recorded directory. Use only for trusted lab verification |
| `--undo` | Restore the saved directory and original LaunchAgent if the installed job is unchanged. This leaves the mount alone |

Run the chosen option in place of `--status`. The helper uses the guest's authenticated working-directory endpoint. The token stays inside the VM. Backups and the installed hook live under `~/.local/share/noca-workspace`. A failed optional check may leave the live directory changed. Inspect status and the existing task before retrying. The login hook never starts a model task.

## Open the panel

From inside tmux with popup support, install the panel once.

```sh
python3 -I scripts/noca-panel.py --install
```

This installs `~/.local/bin/noca-panel.py` and binds **prefix then Shift+Y** in the current server. Use your configured prefix, for example Ctrl+A. With multiple or custom config files, add the printed binding once to the active config to keep it across restarts. An existing unrelated binding is preserved. For an earlier panel run `python3 -I scripts/noca-panel.py --upgrade`. It backs up the recognized copy before replacing it. To launch directly, run `python3 -I ~/.local/bin/noca-panel.py`.

The panel follows a single unfinished task first. For multiple unfinished tasks inspect the native Tasks tab. Starting another task does not resolve a pending approval.

| Key | What to expect |
|---|---|
| **r** Review | Inspect the complete pending batch. **y** approves only that request, **n** denies it and Enter leaves it pending |
| **a** Automatic | Start a new task with `--approve-tools`. Approval lasts for that task only. This can authorize tools across the whole share |
| **e** Edit file | Pick one existing UTF-8 file up to 1 MiB. Exact reads are approved. Review the proposed diff before approving a write |
| **h** History | Reopen a finished task without rerunning it. Use `/text` to filter and select the displayed row number |

Edit mode compares the Mac and guest file hashes, keeps the original under `~/.local/share/noca-panel/edits` and checks for changes again at approval. It blocks shell commands, links, other paths and multi-call batches. For HTML it also compares parsed tags, attributes and script/style content. Review the diff yourself. These checks cannot prevent another process from modifying the file. Check the final bytes and your Git diff before committing. Backups can contain sensitive content.

## Find the result

Use **r** for the report, **v** for evidence checks and **o** for saved terminal output. Use **p/n** to page, **/text** to find text and **c** to copy the report. Keep raw logs private. For an older task use `python3 -I ~/.local/bin/noca-panel.py --view TASK_ID` with its actual ID.

A successful harness status can still omit requested results. The panel compares evidence IDs, saved steps, command results and project coverage when available. An evidence match does not prove an answer is correct. If a plan failed without observations, see [troubleshooting](operations.md) before starting a new task.
