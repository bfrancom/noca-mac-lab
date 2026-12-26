---
name: terminal-plan
description: 'For terminal tasks, give each new step a unique string id. Example step for propose_plan: {"id":"s1","description":"Describe the requested terminal operation","profile":"terminal_use","dependencies":[],"reuse":false,"skills":["terminal-workflow"]}. Adapt the description to the task. Check every id before submitting.'
kind: planning
---

# Terminal planning

For a simple terminal query, use one step when possible. Use the original user request as the requirement.
For dependent steps, assign distinct string IDs and reference earlier IDs in dependencies.
Use terminal-workflow for terminal execution. Preserve approval requirements.
