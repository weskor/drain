# Working on drain

Blood package, pinned to compiler 0.0.20. Read Blood's `skills/blood/SKILL.md` first; do not guess syntax.

- `./check.sh` must pass before any change lands. Tests use only folders they made themselves.
- Only `Removal` removes anything. It comes from `start_removal`, which checks everything again first.
- When git, the disk or a lock gives no clear answer, the folder stays.
- `report.blood` and `checklist.blood` stay free of I/O.
- In the checklist only `y`, after Enter, starts removing.
- Names from the disk go to a person only through `path_text`.
- `after-merge` removes without asking, so it takes only what is certain, and it never fails a merge.
- Tests set `HOME`, `DRAIN_TEMP` and `XDG_STATE_HOME` to their own folder, so they never see real builds.
