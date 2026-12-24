#!/bin/sh
# Everything that must pass before a change lands. Needs blood, clang, git, tmux and python3.
set -eu
cd "$(dirname "$0")"
blood check
blood test
rm -f drain
blood build -o drain
python3 tests/e2e.py ./drain
