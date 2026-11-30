#!/usr/bin/env bash
# Install π0.5 into one folder (draws_and_second_family/PLAN.md section 3.2, RUN_GUIDE.md): openpi at the commit of
# cells.json with its LIBERO submodule, the server environment from openpi's lock file (uv sync --frozen, as openpi's
# scripts/docker/serve_policy.Dockerfile), the LIBERO client environment (uv pip sync of the three files of openpi's
# examples/libero/Dockerfile: Python 3.8, MuJoCo 3.2.3, robosuite 1.4.1, numpy 1.22.4, torch 1.11.0+cu113), the LIBERO
# config, the 16 checkpoint files and the PaliGemma tokenizer, each downloaded at the generation number of cells.json.
#   bash draws_and_second_family/pi05_setup.sh <folder>
# Run by run_pod.sh on every π0.5 pod. A step whose result is already in the folder is skipped; run_cell.py
# --pi05-verify then checks commits, versions, sizes, CRC32C checksums and SHA-256 of everything this script installs.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
H=${1:?folder}
mkdir -p "$H"
H=$(cd "$H" && pwd)
export DEBIAN_FRONTEND=noninteractive GIT_LFS_SKIP_SMUDGE=1 UV_LINK_MODE=copy
export UV_CACHE_DIR=$H/uv-cache UV_PYTHON_INSTALL_DIR=$H/python
read -r REPO COMMIT LIBERO UV_VER PY_SERVER PY_CLIENT INDEX <<< "$(python3 - "$HERE/cells.json" <<'EOF'
import json, sys
p = json.load(open(sys.argv[1]))["pi05"]
print(p["openpi_repo"], p["openpi_commit"], p["libero_commit"], p["uv_version"], p["server_python"],
      p["client_python"], p["torch_index"])
EOF
)"
step() { echo "$(date '+%F %T') $*"; }

step "system packages for MuJoCo rendering with EGL (openpi's examples/libero/Dockerfile and the OpenVLA pods)"
apt-get update -qq > /dev/null
apt-get install -y -qq git git-lfs curl libegl1 libgl1 libglew-dev libosmesa6-dev libgles2-mesa-dev libglfw3-dev \
  libglib2.0-0 libsm6 libxrender1 libxext6 > /dev/null
if ! grep -qs libEGL_nvidia /usr/share/glvnd/egl_vendor.d/*.json; then   # as openpi's examples/libero/Dockerfile
  mkdir -p /usr/share/glvnd/egl_vendor.d
  echo '{"file_format_version" : "1.0.0", "ICD" : { "library_path" : "libEGL_nvidia.so.0" }}' \
    > /usr/share/glvnd/egl_vendor.d/10_nvidia.json
fi

if [ -f "$H/INSTALL_OK.json" ]; then   # installed and verified by an earlier π0.5 pod (on the volume): read only
  step "installed and verified earlier ($H/INSTALL_OK.json): nothing else to install"
  exit 0
fi

step "uv $UV_VER"
UV=$H/uv/bin/uv
if [ ! -x "$UV" ] || [ "$("$UV" --version | awk '{print $2}')" != "$UV_VER" ]; then
  rm -rf "$H/uv"
  python3 -m pip install -q --target "$H/uv" "uv==$UV_VER"
fi
"$UV" --version
"$UV" python install "$PY_SERVER" "$PY_CLIENT"

step "openpi at $COMMIT, LIBERO submodule at $LIBERO"
if [ ! -d "$H/openpi/.git" ]; then
  rm -rf "$H/openpi"
  git clone -q "$REPO" "$H/openpi"
fi
git -C "$H/openpi" fetch -q origin "$COMMIT" 2>/dev/null || true
git -C "$H/openpi" checkout -q "$COMMIT"
git -C "$H/openpi" submodule update -q --init third_party/libero
[ "$(git -C "$H/openpi" rev-parse HEAD)" = "$COMMIT" ] || { echo "openpi is not at $COMMIT"; exit 1; }
[ "$(git -C "$H/openpi/third_party/libero" rev-parse HEAD)" = "$LIBERO" ] || { echo "LIBERO is not at $LIBERO"; exit 1; }

step "server environment (Python $PY_SERVER, openpi's uv.lock)"
if [ ! -f "$H/venv-server/.draws_installed" ]; then
  rm -rf "$H/venv-server"
  "$UV" venv -q --python "$PY_SERVER" "$H/venv-server"
  (cd "$H/openpi" && UV_PROJECT_ENVIRONMENT="$H/venv-server" "$UV" sync -q --frozen --no-dev)
  # as serve_policy.Dockerfile: openpi's replacement files for transformers (used by its PyTorch models only)
  TDIR=$("$H/venv-server/bin/python" -c "import os, transformers; print(os.path.dirname(transformers.__file__))")
  cp -r "$H/openpi/src/openpi/models_pytorch/transformers_replace/"* "$TDIR/"
  touch "$H/venv-server/.draws_installed"
fi

step "LIBERO client environment (Python $PY_CLIENT, openpi's examples/libero requirements)"
if [ ! -f "$H/venv-client/.draws_installed" ]; then
  rm -rf "$H/venv-client"
  "$UV" venv -q --python "$PY_CLIENT" "$H/venv-client"
  (cd "$H/openpi" && "$UV" pip sync -q --python "$H/venv-client/bin/python" examples/libero/requirements.txt \
    third_party/libero/requirements.txt packages/openpi-client/pyproject.toml --extra-index-url "$INDEX" \
    --index-strategy=unsafe-best-match)
  touch "$H/venv-client/.draws_installed"
fi
mkdir -p "$H/libero_config"
R=$H/openpi/third_party/libero/libero/libero
printf '%s\n' "benchmark_root: $R" "bddl_files: $R/bddl_files" "init_states: $R/init_files" \
  "datasets: $R/../datasets" "assets: $R/assets" > "$H/libero_config/config.yaml"

step "checkpoint and tokenizer, at the generations of cells.json"
python3 - "$HERE/cells.json" "$H" > "$H/downloads.tsv" <<'EOF'
import json, os, sys, urllib.parse
p = json.load(open(sys.argv[1]))["pi05"]
home = sys.argv[2]
ck, tok = p["checkpoint"], p["tokenizer"]
def url(bucket, name, generation):
    return (f"https://storage.googleapis.com/download/storage/v1/b/{bucket}/o/{urllib.parse.quote(name, safe='')}"
            f"?generation={generation}&alt=media")
rows = [(url(ck["bucket"], ck["prefix"] + rel, f["generation"]), os.path.join(home, "checkpoints", "pi05_libero", rel),
         f["size"]) for rel, f in sorted(ck["files"].items())]
rows.append((url(tok["bucket"], tok["object"], tok["generation"]),
             os.path.join(home, "openpi_data", "big_vision", tok["object"]), tok["size"]))
for u, dest, size in rows:
    if not (os.path.exists(dest) and os.path.getsize(dest) == size):
        print(f"{u}\t{dest}")
EOF
fetch() { # url dest: download to dest.partial, then move into place
  mkdir -p "$(dirname "$2")"
  curl -sS --fail --retry 5 --retry-delay 10 -o "$2.partial" "$1" && mv "$2.partial" "$2"
}
export -f fetch
if [ -s "$H/downloads.tsv" ]; then
  tr '\t' '\n' < "$H/downloads.tsv" | xargs -d '\n' -n 2 -P 6 bash -c 'fetch "$0" "$1"'
fi
step "done: run_cell.py --pi05-verify checks every file"
touch "$H/SETUP_DONE"
