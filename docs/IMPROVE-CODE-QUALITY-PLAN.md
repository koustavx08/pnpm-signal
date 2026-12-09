# Improve Code Quality Plan

## Context
Started 2026-12-10. Signal is a research and paper-trading desk for Indian stocks. Worst failure: showing an unverified or manipulated claim as fact, or failing during a live demo.
Stack: FastAPI, SQLite, Rust core, React + Vite. Outbound: NVIDIA NIM, Yahoo Finance, RSS feeds. No real users or user data yet.
Starting module (changing next, most churn): `signal_core/api.py` and the data it calls.

## Phase Status
| Phase | Skill | Status | Artifact | Date |
|---|---|---|---|---|
| 1 Build the safety net | working-with-legacy-code | done | TESTING.md, TECH-DEBT.md | 2026-12-10 |
| 2 Make the code readable | clean-code | pending | TECH-DEBT.md | |
| 3 Apply named refactorings | refactoring-patterns | pending | TECH-DEBT.md | |
| 4 Reduce complexity | software-design-philosophy | pending | TECH-DEBT.md | |
| 5 Draw the architecture boundary | clean-architecture | pending | ARCHITECTURE.md | |
| 6 Lock in the habits | pragmatic-programmer | pending | TECH-DEBT.md | |
| 7 Make it survive production | release-it | pending | RELIABILITY.md | |
| 8 Size for real load | system-design | pending | ARCHITECTURE.md, RELIABILITY.md | |
| 9 Get the data layer right | ddia-systems | pending | ARCHITECTURE.md | |

## Key Decisions
| Date | Phase | Decision | Rationale |
|---|---|---|---|
| 2026-12-10 | all | Run all nine phases, taking the recommended option at each decision; local commits only | Chosen by the project owner |
| 2026-12-10 | 1 | Bugs found while testing are recorded, then fixed in their own commit | Keeps structure and behaviour changes apart |

## Next Actions
- [ ] Phase 2 (agent)
