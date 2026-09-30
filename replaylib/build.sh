#!/usr/bin/env bash
# Build replaylib.dll with MSYS2 UCRT64 GCC (C:\msys64\ucrt64\bin), as rl/engine/build.sh. Run from Git Bash.
set -euo pipefail
export PATH="/c/msys64/ucrt64/bin:$PATH"
cd "$(dirname "$0")"
g++ -O3 -march=native -std=c++17 -Wall -shared -static -o replaylib.dll replaylib.cpp
echo "built: replaylib/replaylib.dll"
