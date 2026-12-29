# Verification and handoff

## Evidence from the reference lab

- The host CLI and running target controllers reported 0.0.2. The existing sandbox was retained through the CLI upgrade. The native executor and planner used the local Bolt profile with the three saved settings.
- The old target ran in Lima plain mode, which ignored mounts. The replacement uses a guest agent and one writable project share. A NOCA task reported the replacement hostname and accessible mount.
- Opening the controller ports preceded application readiness. An authenticated computer readiness result changed from an unavailable semantic worker to every component ready after accessibility setup and worker recovery. The exact recovery timing may vary.
- A launchd-managed router and Ollama served a successful hostname and memory query. After a target stop and restart the three controllers had new process IDs and reported healthy, ready and owned. A complete Mac reboot, all GUI actions and every model response remain unverified.

## Subsequent lab checks

- After moving the share to `~/dev`, the operator verified a temporary write in both directions and all three controllers reported ready. The VM path stayed `/workspace`.
- The popup recorded a tool decision. An earlier run wrote to a relative path under the controller installation directory. A later task read the existing HTML title and stylesheet using the absolute workspace path after the `plan-call` upload. This validates that read only.
- One verification task returned `/workspace` from `pwd -P` and in the terminal observation. The controller already reported this directory when the hook was installed. A fresh macOS login with this hook remains unverified.

## What this distribution checks

`python3 scripts/check.py` checks local links, TOML, skill examples, plist rendering, Bash syntax and diagnostic behavior against matching and deliberately incorrect synthetic output. Mocked Mac tests cover approval modes, history, incomplete reports, stale or unsafe edits, migration, restoration, directory checks and login rollback. They never contact a live controller. It checks the watcher filter with jq and syntax with Fish when available. On Linux it also simulates registration using disposable files and mocked tools if jq, /usr/bin/openssl, GNU utilities and Python with PyYAML are available. Use a disposable unprivileged test environment. Look for SKIP lines. Do not run with Python optimization enabled because the fixtures use assertions.

The setup script adds an AT-SPI probe and checks registry address collisions without reserving an old guest address. The Fish installer protects existing functions. Templates substitute the current home directory. These distribution changes and the diagnostic utilities need real Mac validation after review. Passing fixtures do not prove deployment.

## Small defensive coding exercise

The [worked example](../examples/denied_logins/summary.py) counts denied logins using only synthetic account IDs. Its [six tests](../examples/denied_logins/test_summary.py) cover malformed rows, accepted logins, repeated denials and mixed accounts. For guest work copy only this example into an empty, authorized project subdirectory. Ask the agent to add a test for a generator input without weakening any existing assertion. Run `python3 -m unittest -v` from that directory and review both the diff and the test output. Keep generated data out of this management repo.

## Handoff format

Record the target and component versions, scoped change, checks with observed outcomes, skipped checks, any outstanding approval and the next reversible action. Preserve private supporting evidence separately. For future upgrades, compare the [release notes](https://github.com/NVIDIA/NOCA/releases), installed CLI help and the [CLI reference](https://github.com/NVIDIA/NOCA/blob/main/docs/cli/README.md) before changing version pins.
