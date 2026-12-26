---
name: terminal-workflow
description: 'Use for all terminal commands, coding, debugging and system administration. Every plan step requires a string id such as "s1", description, profile, dependencies, reuse and skills. Use terminal_use. Never include action or nested steps.'
kind: execution
profiles:
  - terminal_use
---

# Terminal Workflow

## Planning

Use this exact structure for new steps:

{"id":"s1","description":"Describe the requested operation","profile":"terminal_use","dependencies":[],"reuse":false,"skills":["terminal-workflow"]}

Always use string IDs such as "s1" and "s2".
Only reuse successfully completed steps with evidence.

## Execution

Use the terminal controller for target operations.
Inspect existing files before modifying them.
Make minimal changes.
Verify results using actual command output.
Respect approval requirements.

## Completion

When calling terminate, use exactly these four fields:

{"status":"completed","conclusion":"The actual result","evidence":["ACTUAL_OBSERVATION_ID"],"state":"Describe target changes"}

OMIT THE OPTIONAL FACTS FIELD ENTIRELY.
Put all relevant results in conclusion.
Replace example values with actual observed values.
Use failed status when execution fails.
Never fabricate evidence.

## Verification

When calling assess, follow this exact structure:

{"conclusion":"Actual result","requirements":[{"requirement_id":"r1","status":"satisfied","reason":"Verified by command output","evidence":[{"step_id":"s1","observation_id":"ACTUAL_OBSERVATION_ID"}]}]}

Replace example values with actual values.
Include every requirement exactly once.
Valid statuses are satisfied, unmet and unknown.
Always include status and reason.
Never claim success without supporting evidence.
