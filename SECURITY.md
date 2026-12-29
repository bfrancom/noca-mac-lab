# Security boundaries

Use this lab only on systems and data you are authorized to handle. Start with synthetic records. Do not put production credentials, live incident evidence or client data into this example environment.

| Boundary | Control to check | Residual risk |
|---|---|---|
| Mac to Debian | One writable virtiofs mount, verified path and guest identity | Guest changes propagate to the host. A changed build script could execute later on the Mac |
| Mac to management SSH | Guest key obtained over Lima, source/user/destination-specific password rule, no default password login | The guest login has sudo. Host compromise or trusted-process compromise defeats this boundary |
| Sandbox to controllers | TLS, service authentication, registered ownership and application readiness | Guest services were seen on wildcard listeners. Keep access within the authorized lab network. Ignoring forwarded ports does not filter the guest network |
| Inference | Verify both aliases, provider and loopback listeners. Keep Ollama cloud features disabled | Local routing alone does not prevent downloads, tool egress or logging. This lab is networked |
| Human to agent | Manual review by default, precise paths, minimal actions | A pre-approved task can invoke any available tool. Repository files or documents can contain hostile instructions |

## Before running code

- Run host management scripts from a trusted copy outside the writable share, including outside `~/dev` after migration. A checkout in the share is guest-editable. The default dedicated folder limits exposure. Sharing `~/dev` grants the guest write access across every project, including hidden files and Git metadata. Back it up or commit reviewed changes before agent writes. Review diffs in a trusted environment before running them.
- The panel project choice guides the model. Only the existing-file mode checks individual file requests. A separate client can bypass that review. Review backups and task output locally and keep them private.
- Check the actual sandbox link and mount. The VM's terminal working directory may be the controller installation directory. Always use explicit paths for project work.
- Keep keys, service tokens, generated login files, local NOCA state, shell histories, transcripts and audit records outside version control. Review staged files and history before publishing. Ignore rules alone cannot protect secrets.
- If a host key, address, mount or tool scope changes unexpectedly, pause the task and inspect through Lima. Do not turn off host-key or certificate checks. If a secret may have leaked, stop sharing the material and arrange revocation and rotation.
- For an incident report, provide the component version, a synthetic reproducer, expected and actual behavior, and a minimal redacted error. Avoid sharing complete task result JSON.
