# drain

Coding agents work in many copies of a project, and every copy gets its own build folder. `drain` looks
over your computer, suggests which build folders can go, and removes them when you say so. Written in
[Blood](https://github.com/anomalyco/blood).

```sh
drain          # suggest; changes nothing
drain clean    # remove what it suggests, after asking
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

To see every build folder in some projects, or clear just those:

```sh
drain ~/workspace
drain clean ~/workspace/app
```

To choose with [`bite`](https://github.com/weskor/bite):

```sh
drain --paths | bite -m | xargs -rd '\n' drain clean
```

## After every merge

Git 2.54 and newer can run `drain` after each merge or pull, in every project, whether you or an agent
did it. A project's own hooks keep working.

```sh
git config --global hook.drain.event post-merge
git config --global hook.drain.command 'drain after-merge'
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

A folder stays while cargo is building in it or a program runs from it. The second check needs Linux.
All of this is checked again just before removing.

## What "merged" means

A worktree with nothing uncommitted, whose commits are all in `main`, `master` or the remote's default
branch. A squashed merge counts when every file the branch changed is the same there now; if someone
changed those files again afterwards, `drain` cannot tell and leaves the worktree alone.

Files that git ignores, such as `.env`, are not looked at, so check for those before you remove a
worktree yourself.

Sizes are the space files take on disk. On btrfs and similar, files can share space or be compressed, so
you may get back less.

## Build

Needs Clang 16 or newer and Blood 0.0.20.

```sh
blood build -o drain
install -m 755 drain ~/.local/bin/
```

`./check.sh` runs every test. MIT licensed.
