#!/bin/sh
# Build a pinned StonkGuy/FEX release inside the FX SteamOS guest; no game files are modified.
# Usage: build-fex.sh confirmed|newer   (see "builds" in versions.json)
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
BUILD=${1:-confirmed}
[ "$(uname -s)" = Linux ] && [ "$(uname -m)" = aarch64 ] || {
  echo 'Build inside the ARM64 FX SteamOS guest, not on macOS.' >&2; exit 1;
}
value() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["builds"][sys.argv[2]][sys.argv[3]])' "$ROOT/versions.json" "$BUILD" "$1"; }
TAG=$(value tag)
TREE=$(value tree)
WORK=${WORK:-$HOME/.cache/helldivers2-mac-eac-fix}
SRC=$WORK/FEX-$TAG
STAGE=${STAGE:-$HOME/.local/share/helldivers2-mac-eac-fix/stage}
matches() { [ "$(git -C "$SRC" rev-parse -q --verify 'HEAD^{tree}' 2>/dev/null)" = "$TREE" ] && git -C "$SRC" diff --quiet HEAD; }

if ! matches; then
  rm -rf "$SRC"   # absent, or left incomplete by an interrupted download
  mkdir -p "$WORK"
  echo "Downloading FEX $TAG..."
  git -c advice.detachedHead=false clone -q --depth 1 --branch "$TAG" https://github.com/StonkGuy/FEX.git "$SRC"
  matches || { echo "FEX $TAG is not the verified source; nothing was built." >&2; exit 1; }
fi
git -C "$SRC" submodule update -q --init --recursive --depth 1
echo "Building FEX $TAG..."
cmake -S "$SRC" -B "$SRC/build-steam" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ \
  -DBUILD_STEAM_SUPPORT=ON -DBUILD_TESTING=OFF -DBUILD_THUNKS=OFF \
  -DBUILD_FEXCONFIG=OFF -DENABLE_LTO=OFF -DENABLE_ASSERTIONS=OFF -DUSE_LINKER=lld \
  -DTUNE_CPU=apple-m1 -DCMAKE_CXX_SCAN_FOR_MODULES=OFF -DCMAKE_INSTALL_PREFIX=/usr
cmake --build "$SRC/build-steam" -j"${JOBS:-4}"
rm -rf "$STAGE"
DESTDIR="$STAGE" cmake --install "$SRC/build-steam" --component Runtime
echo "Built FEX $TAG."
