# drain

Coding agents work in many copies of a project, and every copy gets its own build folder. `drain` shows
where those are, how big they are and which copies look finished, and clears the ones you name.
Written in [Blood](https://github.com/anomalyco/blood).

```sh
drain ~/workspace              # look; changes nothing
drain clean ~/workspace/app    # remove the build folders in one checkout, after asking
```

```
SIZE    STATE                  LAST COMMIT    WHERE
368 GB  finished               3 days ago     ~/.herdr/worktrees/app/lane1
123 GB  14 commits only here   today          ~/workspace/app-spike
55 GB   project                3 days ago     ~/workspace/app
```

Git worktrees are found wherever they are. To choose with [`bite`](https://github.com/weskor/bite):

```sh
drain --paths ~/workspace | bite -m | xargs -rd '\n' drain clean
```

## What it removes

Only build folders: a `target` that cargo made, or a `node_modules` beside a `package.json`. Git must
ignore the folder and track nothing in it. Links are not followed. Never code, commits or worktrees.

A folder stays while cargo is building in it or a program runs from it. The second check needs Linux.
All of this is checked again just before removing.

## What "finished" means

A worktree with nothing uncommitted, whose commits are all in a remote branch or in `main` or `master`
too. Work that was squashed when it was merged still counts as "only here". Files that git ignores,
such as `.env`, are not looked at, so check for those before you remove a worktree yourself.

Sizes are the space files take on disk. On btrfs and similar, files can share space or be compressed, so
you may get back less.

## Build

Needs Clang 16 or newer and Blood 0.0.20.

```sh
blood build -o drain
install -m 755 drain ~/.local/bin/
```

`./check.sh` runs every test. MIT licensed.
