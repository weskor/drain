# Contributing

## Checks

You need Linux, Blood 0.0.20, Clang 16 or newer, git, tmux and Python 3.

```sh
blood pkg fetch             # once, after cloning
blood check && blood test   # while you work
./check.sh                  # everything; must pass before a change lands
```

`check.sh` also runs the built program on throwaway projects. To run only some of those tests, name
them: `tests/e2e.py ./drain it_asks_first`.

A change to what gets removed needs a test for what must stay. For anything large, open an issue first.

## Layout

| File | Holds |
|---|---|
| `main.blood` | commands, questions, the merge hook |
| `disk.blood` | finding, measuring, checking and removing |
| `checklist.blood` | the checklist: its keys and how it looks; no I/O |
| `screen.blood` | runs the checklist on the terminal |
| `report.blood` | what is suggested and how it is shown; no I/O |

[AGENTS.md](AGENTS.md) has the rules the code keeps to, for people and coding agents alike.

## Releases

Set the version in `main.blood` and `package.blood`, then push a tag such as `v0.2.0`. GitHub builds the
downloads, tests them and publishes them only if every test passes.

## Security

If `drain` can be made to remove something it should not, please report it privately through the
repository's Security tab.
