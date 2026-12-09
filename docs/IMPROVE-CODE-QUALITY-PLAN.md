# Improve Code Quality Plan

## Context
Started 2026-12-10. Signal is a research and paper-trading desk for Indian stocks. Worst failure: showing an unverified or manipulated claim as fact, or failing during a live demo.
Stack: FastAPI, SQLite, Rust core, React + Vite. Outbound: NVIDIA NIM, Yahoo Finance, RSS feeds. No real users or user data yet.
Starting module (changing next, most churn): `signal_core/api.py` and the data it calls.

## Phase Status
| Phase | Skill | Status | Artifact | Date |
|---|---|---|---|---|
| 1 Build the safety net | working-with-legacy-code | done | TESTING.md, TECH-DEBT.md | 2026-12-10 |
| 2 Make the code readable | clean-code | done | TECH-DEBT.md | 2026-12-10 |
| 3 Apply named refactorings | refactoring-patterns | done | TECH-DEBT.md | 2026-12-10 |
| 4 Reduce complexity | software-design-philosophy | done | TECH-DEBT.md | 2026-12-10 |
| 5 Draw the architecture boundary | clean-architecture | done | ARCHITECTURE.md | 2026-12-10 |
| 6 Lock in the habits | pragmatic-programmer | done | TECH-DEBT.md | 2026-12-10 |
| 7 Make it survive production | release-it | done, open rows in RELIABILITY.md | RELIABILITY.md | 2026-12-10 |
| 8 Size for real load | system-design | done | ARCHITECTURE.md, RELIABILITY.md | 2026-12-10 |
| 9 Get the data layer right | ddia-systems | done | ARCHITECTURE.md | 2026-12-10 |

## Key Decisions
| Date | Phase | Decision | Rationale |
|---|---|---|---|
| 2026-12-10 | all | Run all nine phases, taking the recommended option at each decision; local commits only | Chosen by the project owner |
| 2026-12-10 | 1 | Bugs found while testing are recorded, then fixed in their own commit | Keeps structure and behaviour changes apart |

## Next Actions
- [ ] Open items are in the TECH-DEBT.md Debt Ledger (team)

## Notes
Phases 2 to 6 and 8 to 9 were applied to the backend and the desk code touched this session. The Rust core was not reviewed. Sub-skills for phases 3 to 6, 8 and 9 were read after most changes were made and used to check them.
