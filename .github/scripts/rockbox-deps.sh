#!/bin/sh
# Packages needed (inside a Debian container) to build the Rockbox ARM
# toolchain with tools/rockboxdev.sh and then Rockbox itself.
set -eu
export DEBIAN_FRONTEND=noninteractive

# Debian releases past end of life move to archive.debian.org. Bullseye
# (used for the Rockbox 4.0 toolchain, whose gcc 4.9 needs an older host)
# went there after its LTS ended in August 2026.
. /etc/os-release
APT_OPTS=""
if [ "${VERSION_CODENAME:-}" = bullseye ]; then
    rm -f /etc/apt/sources.list.d/*
    cat > /etc/apt/sources.list <<'SOURCES'
deb http://archive.debian.org/debian bullseye main
deb http://archive.debian.org/debian bullseye-updates main
deb http://archive.debian.org/debian-security bullseye-security main
SOURCES
    # archived releases' Release files are past their Valid-Until date
    APT_OPTS="-o Acquire::Check-Valid-Until=false"
fi

apt-get $APT_OPTS update -qq
apt-get $APT_OPTS install -y -qq --no-install-recommends \
    build-essential ca-certificates git perl zip unzip bzip2 xz-utils \
    wget curl patch texinfo flex bison gawk automake autoconf libtool libtool-bin \
    libgmp-dev libmpfr-dev libmpc-dev zstd >/dev/null
git config --global --add safe.directory '*'
