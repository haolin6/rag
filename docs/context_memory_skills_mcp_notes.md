# Context, Memory, Skills, and MCP Notes

## Current Position

The project now has repo-local agent guidance in `AGENTS.md`. That is enough for repeatable local development and interview walkthroughs. A heavier memory/MCP layer should wait until there is a concrete workflow that needs it.

## What To Add Later

| Capability | Add when | Minimal shape |
| --- | --- | --- |
| Durable project memory | Repeated runs need to remember validated claims and rejected claims. | Append-only claim notes plus links to verification reports |
| Skill-style workflow | The same verification or demo-prep procedure is repeated often. | A small local skill with commands and expected outputs |
| MCP connector | External systems become part of the demo. | Read-only connector first, then write actions behind approval |
| Human review queue | Review loop needs real escalation. | Store draft, evidence, reviewer verdict, and human label |

## Pitfalls To Avoid

- Do not add memory just to make the project sound agentic.
- Do not let memory override current eval reports.
- Do not claim MCP integration until a connector is actually wired and tested.
- Do not use tool traces as quality evidence unless there is an eval result or manual review artifact tied to them.
