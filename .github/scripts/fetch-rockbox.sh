#!/bin/sh
# fetch-rockbox.sh stable|daily DIR: shallow-fetch the pinned Rockbox commit.
set -eu
. plugin/rockbox-refs.env
case "$1" in stable) REF=$STABLE_REF ;; daily) REF=$DAILY_REF ;; esac
git init -q "$2"
git -C "$2" remote add origin https://github.com/Rockbox/rockbox.git
git -C "$2" fetch -q --depth 1 origin "$REF"
git -C "$2" checkout -q FETCH_HEAD
