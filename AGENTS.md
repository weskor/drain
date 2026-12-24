# Working on drain

Blood package, pinned to compiler 0.0.20. Read Blood's `skills/blood/SKILL.md` first; do not guess syntax.

- `./check.sh` must pass before any change lands. Tests use only folders they made themselves.
- Only `remove_build` removes anything, and it checks everything again first.
- When git, the disk or a lock gives no clear answer, the folder stays.
- `report.blood` stays free of I/O.
- Names from the disk go to a person only through `path_text`.
- `after-merge` removes without asking, so it takes only what is certain, and it never fails a merge.
- Tests set `HOME`, `DRAIN_TEMP` and `XDG_STATE_HOME` to their own folder, so they never see real builds.
