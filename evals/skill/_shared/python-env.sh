#!/usr/bin/env bash
# Scaffold for skill-eval cases: give the run a local Python with the plotting stack.
# The eval sandbox has no network, so `uv run --with ...` cannot fetch packages inside a
# run. This runs before the run, outside the sandbox, and builds .venv in the workspace
# from the uv cache (it may download if the cache is cold).
set -euo pipefail
home=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory 2>/dev/null | awk '{print $2}' || true)
home=${home:-$(getent passwd "$(id -un)" | cut -d: -f6)}
export PATH="/opt/homebrew/bin:/usr/local/bin:$home/.local/bin:$PATH"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$home/.cache/uv}"
# Base the venv on a system Python: the sandbox cannot read uv-managed interpreters under $HOME.
uv venv -q .venv --python "$(command -v python3.12 || command -v python3)"
uv pip install -q --python .venv/bin/python matplotlib numpy pandas pyyaml vl-convert-python
mkdir -p out
