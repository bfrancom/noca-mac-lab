# Optional macOS login jobs

These are user LaunchAgents. They run after login. Keep setup files outside the writable project share. Check `launchctl list` and existing files under `~/Library/LaunchAgents` first. Skip this page if the jobs are already present and working.

1. Verify Colima starts under the intended account and that NOCA's gateway and relay are healthy. The templates cover only the three custom jobs. Lima has its own [autostart command](https://lima-vm.io/docs/usage/autostart/), `limactl autostart enable --condition=login noca-work`.
2. Run `python3 scripts/render-login.py` at the repository root. It renders the templates in `.local/login`, with this Mac's home path. It refuses to overwrite the directory. Inspect each file with `plutil -p` and lint with `plutil -lint .local/login/*.plist`. Launchd expects the Homebrew and CLI paths documented in [setup](setup.md).
3. Arrange a maintenance window if moving from manual services. Identify each current listener and stop only the manually started instances you own. Avoid a duplicate server on either port. Never disable system protections to load a downloaded file.
4. In Fish, use the following block once per missing job. Begin with `ollama`, then set the suffix to `router`, then `controllers`. Verify each step before loading another.

```fish
set suffix ollama
set job local.noca.$suffix
set dest "$HOME/Library/LaunchAgents/$job.plist"
mkdir -p "$HOME/Library/LaunchAgents"
if not test -e "$dest"; and not test -L "$dest"; and not launchctl print gui/(id -u)/$job >/dev/null 2>&1
    install -m 600 ".local/login/$job.plist" "$dest"; and launchctl bootstrap gui/(id -u) "$dest"
else
    echo "Already installed or loaded. Inspect before changing."
end
launchctl print gui/(id -u)/$job
```

5. The controller starter waits for display :0, retries at most 36 times with five seconds between attempts and exits after service startup. A dash for its PID with last exit 0 is expected. Inspect `~/Library/Logs/local.noca.controllers.out.log` and its error log locally. Router and Ollama should have persistent PIDs. If a loader rejects a file, check ownership, source, signature where applicable and launchd logs. Lint alone cannot establish trust.
6. Run the [checks](operations.md) now and again after a full Mac login. A guest restart has been observed. A full host login remains to be tested.

For rollback during authorized maintenance, boot out only a job you installed using `launchctl bootout gui/(id -u)/$job`. Move its matching plist outside LaunchAgents, preserving it for review, and restore the previous service manager if appropriate. The controller job only starts services. Unloading it does not stop the VM or those services.

## Optional terminal directory hook

After the controller job works, follow [workspace and panel](workspace.md) to set the terminal controller directory after startup. The rendered template stays independent of this option. Replacing a patched plist loses its hook. Undo the hook before replacing the job and reinstall it afterward.
