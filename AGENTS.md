# AGENTS.md

Extracted from SPEC.md section 15. SPEC.md is the source of truth.

| Agent | Owns | Must not touch |
| --- | --- | --- |
| **SIM** | `sim/`, `tests/`, `recorded/` | `web/` |
| **WEB** | `web/`, mock snapshot generator `web/mock.js` (a scripted fake feed so WEB works before SIM does) | `sim/` |
| **GLUE** | `server/`, `README.md`, record/replay tooling, packaging | `sim/` internals, `web/` internals |

GLUE can be the same session as SIM after M0.

Rules for all agents (`AGENTS.md` copies this):

1. Read `SPEC.md` first. Smallest change that satisfies the spec. No new dependencies.
2. Commit every 30 minutes, small commits, message format `M1: courier movement`. Tag each milestone `m0`..`m4`.
3. Run `pytest -q` before committing sim changes; keep green.
4. No unrequested refactors. No new abstractions. No placeholder TODOs in committed code.
5. If a spec rule is infeasible in time, implement the simpler version listed under "cut" and note it in `DECISIONS.md`.
6. Before finishing a milestone, actually run the app, take a screenshot or short recording if you can, and describe what is visible.
7. Never leave the main branch broken at a milestone tag; fix or revert.
8. Tuning order when a demo metric looks wrong: `config.py` constants first, then logic.

Section 9 (snapshot schema) is frozen. Do not change it without Oleh's approval; record any approved change in DECISIONS.md.
