#!/usr/bin/env bash
# Added for HD2 Launcher: build the x86-64 Linux half of FX's GPTK client (Neptune), which FX ships for ARM64 Proton only.
# Usage: build-nptunix.sh MESA_CHECKOUT SYSROOT OUTPUT   (checkout: guest/neptune/source.env of FX 1.11.1, its patches applied;
# sysroot: Debian 11 amd64 libc6-dev, libgcc-10-dev, libxcb-{dri3,present}-dev, libdrm-dev, so old Steam runtimes can load it)
set -euo pipefail
src=$1/src/virtio/neptune/nptunix sys=$2 out=$3
here=$(cd "$(dirname "$0")" && pwd)
clang --target=x86_64-linux-gnu --sysroot="$sys" -nostdlib -fuse-ld=lld -shared -fPIC -O2 -Wall \
    -nostdlibinc -isystem "$sys/usr/include/x86_64-linux-gnu" -isystem "$sys/usr/include" \
    -I"$1/include" -I"$sys/usr/include/libdrm" -include "$here/drm-compat.h" \
    "$src/npt_unix.c" "$src/npt_unix_wsi.c" "$src/npt_unix_virtgpu.c" "$src/npt_display_drm.c" \
    -Wl,-z,defs,-soname,nptunix.so,--build-id=none,-s \
    -L"$sys/usr/lib/x86_64-linux-gnu" -L"$sys/lib/x86_64-linux-gnu" -L"$sys/usr/lib/gcc/x86_64-linux-gnu/10" \
    -lxcb -lxcb-dri3 -lxcb-present -ldrm -l:libpthread.so.0 -l:libdl.so.2 -l:libc.so.6 -lgcc -o "$out"
