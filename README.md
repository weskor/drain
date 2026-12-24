<div align="center">

# drain

**Clears out the build folders that coding agents and git worktrees leave behind.**

[![check](https://github.com/weskor/drain/actions/workflows/check.yml/badge.svg)](https://github.com/weskor/drain/actions/workflows/check.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

</div>

Coding agents work in many copies of a project, and every copy gets its own build folder. `drain` looks
over your computer, suggests which build folders can go, and removes them when you say so. Written in
[Blood](https://github.com/anomalyco/blood).

```sh
drain          # suggest; changes nothing
drain clean    # choose from the suggestions, and remove those
```

```
SIZE    WHY                    WHERE
124 GB  not built for 58 days  ~/workspace/app-spike
11 GB   merged                 ~/.herdr/worktrees/app/lane1
9.3 GB  not built for 34 days  ~/.cache/app-align-target
```

It suggests worktrees whose work is all merged, and anything not built for 14 days (`--days N` changes
that). It searches your home folder, without hidden folders, and also `~/.cache` and `/var/tmp`. Git
worktrees are found wherever they are.

`drain clean` shows the same list to choose from. Everything starts selected; nothing goes until you press
Enter and then `y`. What it did is printed when you close the list.

| Key | Does |
|---|---|
| up, down, `k`, `j`, Page Up, Page Down, Home, End | move |
| Space | select or deselect |
| `a` | select all, or none |
| Enter, then `y` | remove what is selected |
| `q`, Esc, Ctrl-C | go back or leave; while removing: stop |

Without a full terminal, or with its output going elsewhere, it asks one yes-or-no question instead.

To see every build folder in some projects, or clear just those:

```sh
drain ~/workspace
drain clean ~/workspace/app
```

To choose with a fuzzy search, using [`bite`](https://github.com/weskor/bite):

```sh
drain --paths | bite -m | xargs -rd '\n' drain clean
```

## Install

For Linux with git 2.36 and glibc 2.36 or newer, such as Debian 12, Ubuntu 24.04 or Fedora 37:

```sh
name=drain-linux-x86_64   # or drain-linux-arm64
curl -fsSL "https://github.com/weskor/drain/releases/latest/download/$name.tar.gz" | tar -xz
mkdir -p ~/.local/bin && install -m 755 "$name/drain" ~/.local/bin/
```

`~/.local/bin` must be in your `PATH`. There is no version for macOS, because `drain` cannot see there
which programs are still using a folder.

> [!WARNING]
> `drain` deletes files. It is new, and written in a language that is early pre-alpha. It asks first and
> is careful about what it takes, but read the list before you say yes.

## After every merge

Git 2.54 and newer can run `drain` after each merge or pull, in every project, whether you or an agent
did it. A project's own hooks keep working.

```sh
git config --global hook.drain.event post-merge
git config --global hook.drain.command '"$HOME/.local/bin/drain" after-merge'
```

It does not ask. It clears the build folders of that project's worktrees, and only where something was
committed, all of it is in the main branch, nothing is uncommitted, and no program is working there. The
removing happens in the background; `~/.local/state/drain/log` says what was done. A merge on GitHub or
GitLab counts from the moment you pull it.

To turn it off: `git config --global --remove-section hook.drain`.

## What it removes

Only build folders: a `target` that cargo made, or a `node_modules` beside a `package.json`. Git must
ignore the folder and track nothing in it. A cargo folder outside any project counts too, if it has
cargo's own mark. Links are not followed. Never code, commits or worktrees.

A folder stays while cargo is building in it or a program runs from it.
All of this is checked again just before removing.

## What "merged" means

A worktree with nothing uncommitted, whose commits are all in `main`, `master` or the remote's default
branch. A squashed merge counts when every file the branch changed is the same there now; if someone
changed those files again afterwards, `drain` cannot tell and leaves the worktree alone.

Files that git ignores, such as `.env`, are not looked at, so check for those before you remove a
worktree yourself.

Sizes are the space files take on disk. On btrfs and similar, files can share space or be compressed, so
you may get back less.

## Build it yourself

Needs Clang 16 or newer and [Blood](https://github.com/anomalyco/blood#get-started) 0.0.20.

```sh
git clone https://github.com/weskor/drain && cd drain
blood pkg fetch
blood build -o drain
```

## Contributing

Bug reports and pull requests are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). The program includes Blood's standard library and terminal packages, also MIT; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
