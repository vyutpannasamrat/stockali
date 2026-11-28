---
trigger: always_on
---

# STOCKALI Engineering Rules (Agent)

## Always Remember
- Backend Python runs in Docker. Use `cmd /c "docker compose ..."` to run backend commands.
- Python venv at C:\STOCKALI\.venv is broken — do not use it.
- Use `cmd /c` for shell commands so PATH resolves docker, git, node correctly.
- All secrets live in C:\STOCKALI\.env (gitignored). Never hardcode them.

## Signal Tier Discipline
- F0: sales history only
- F0+: sales + inventory/stock availability
- F1: F0+ + views + general searches
- F2: F1 + OOS-searches + notify-me requests
- F3: F2 + unavailable pickup items
- Key comparison: F2 vs F0+ (isolates customer signal value)

## Before Any Code Change
1. Check if the file already exists and read it first.
2. Run tests after changes: `cmd /c "docker compose exec backend pytest tests/ -v"`
3. Never break a working component to add a new feature.

## Git Discipline
- Commit after every completed phase with a clear message.
- Run `cmd /c "git -C C:\STOCKALI add -A && git -C C:\STOCKALI commit -m \"<message>\""`.
