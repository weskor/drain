#!/bin/sh
# Everything that must pass before a change lands. Needs blood, clang, git and python3.
set -eu
cd "$(dirname "$0")"
blood check
blood test
blood build -o drain
python3 tests/e2e.py ./drain
