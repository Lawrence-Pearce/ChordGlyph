#!/bin/sh
# Packages needed (inside a Debian container) to build the Rockbox ARM
# toolchain with tools/rockboxdev.sh and then Rockbox itself.
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
    build-essential ca-certificates git perl zip unzip bzip2 xz-utils \
    wget curl patch texinfo flex bison gawk automake autoconf libtool \
    libgmp-dev libmpfr-dev libmpc-dev zstd >/dev/null
git config --global --add safe.directory '*'
