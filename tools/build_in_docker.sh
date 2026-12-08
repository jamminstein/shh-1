#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Build SHH-1 wholly inside one Linux container: for a Mac whose Docker cannot mount this folder or the toolchain
# (colima and others mount only the folders they were told to, and ./build.sh then finds an empty /opt/jieli).
# The toolchain and the three SDK files are copied into a local image once; the sources go in and build/ comes
# back out through a pipe, so nothing needs mounting.
#   tools/build_in_docker.sh [--release X.Y]      (the arguments are build.sh's)
#   JIELI_TOOLCHAIN  JieLi Linux toolchain (default: ~/.jieli/toolchain)
#   AC79_SDK         JieLi AC79 SDK, or just its three files (default: ~/.jieli/ac79-sdk)
set -e
cd "$(dirname "$0")/.."
TC="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
SDK="${AC79_SDK:-$HOME/.jieli/ac79-sdk}"
[ -x "$TC/pi32v2/bin/clang" ] || { echo "no toolchain in $TC (run tools/get_toolchain.sh)"; exit 1; }
[ -f "$SDK/cpu/wl82/tools/uboot.boot" ] || { echo "no JieLi AC79 SDK files in $SDK"; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker is not running"; exit 1; }
TC="$(cd "$TC" && pwd -P)"
export COPYFILE_DISABLE=1           # (macOS tar: no ._ files; --no-xattrs below: no com.apple.* headers Docker chokes on)
IMAGE="shh1-build:$(basename "$TC" | tr -c 'A-Za-z0-9._\n-' '-')"

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
    T="$(mktemp -d)"
    trap 'rm -rf "$T"' EXIT
    cat > "$T/Dockerfile" <<DOCKER
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pil && rm -rf /var/lib/apt/lists/*
COPY $(basename "$TC") /opt/jieli
COPY cpu /opt/ac79/cpu
ENV JIELI_TOOLCHAIN=/opt/jieli AC79_SDK=/opt/ac79 JIELI_DOCKER=0
WORKDIR /work
DOCKER
    echo "making the image $IMAGE (once)"
    tar --no-xattrs -cf - -C "$T" Dockerfile -C "$(dirname "$TC")" "$(basename "$TC")" \
        -C "$SDK" cpu/wl82/tools/uboot.boot cpu/wl82/tools/cfg_tool.bin cpu/wl82/tools/cfg/eq_cfg_hw.bin |
        docker build --platform linux/amd64 -t "$IMAGE" - >&2
fi

mkdir -p build
OUT="$(mktemp)"                     # (a file, not a pipe: a build that failed must not pass for one that worked)
trap 'rm -f "$OUT"' EXIT
tar --no-xattrs -cf - --exclude ./build --exclude ./.git --exclude '__pycache__' . |
    docker run --rm -i --platform linux/amd64 "$IMAGE" sh -c \
        'tar -xf - && sh build.sh "$@" >&2 && tar -cf - build' sh "$@" > "$OUT" ||
    { echo "build_in_docker.sh: the build failed, build/ is as it was" >&2; exit 1; }
tar -xf "$OUT"
