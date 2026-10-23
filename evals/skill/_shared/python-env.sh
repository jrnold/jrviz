#!/usr/bin/env bash
# Scaffold for skill-eval cases. Runs before each run, outside the sandbox (which has no
# network), and makes Python work offline inside it:
#   .venv/       matplotlib, numpy, pandas, pyyaml, vl-convert for plain `.venv/bin/python`
#   .uv-cache/   the same packages, so `uv run --with ...` and the skill's own `uv run` scripts
#   uv.toml      points uv at that cache, offline, using a system Python (uv-managed
#                interpreters under $HOME are unreadable in the sandbox)
set -euo pipefail
home=$(dscl . -read "/Users/$(id -un)" NFSHomeDirectory 2>/dev/null | awk '{print $2}' || true)
home=${home:-$(getent passwd "$(id -un)" | cut -d: -f6)}
export PATH="/opt/homebrew/bin:/usr/local/bin:$home/.local/bin:$PATH"
py=$(command -v python3.12 || command -v python3)
pkgs=(matplotlib numpy pandas scipy statsmodels "pyyaml>=6" vl-convert-python)

export UV_CACHE_DIR="$PWD/.uv-cache"
uv venv -q .venv --python "$py"
uv pip install -q --python .venv/bin/python "${pkgs[@]}"
with=(); for p in "${pkgs[@]}"; do with+=(--with "$p"); done
uv run -q --no-project --python "$py" "${with[@]}" python -c pass   # warm the cache for `uv run --with`
uv run -q --no-project --python "$py" --with "pyyaml>=6" python -c pass  # the skill scripts' inline deps

cat > uv.toml <<TOML
cache-dir = ".uv-cache"
offline = true
python-preference = "only-system"
python-downloads = "never"
TOML
# uv looks for config from a script's own directory, and the skill's scripts live in the
# plugin, outside the workspace. Inside a run $HOME is the workspace's parent
# (<run>/home/cwd), so write the same settings as user-level config there too.
if [ "$(basename "$(dirname "$PWD")")" = home ]; then
  mkdir -p ../.config/uv
  sed "s|\".uv-cache\"|\"$PWD/.uv-cache\"|" uv.toml > ../.config/uv/uv.toml
fi
mkdir -p out
