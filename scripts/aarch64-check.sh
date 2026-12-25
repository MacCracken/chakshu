#!/bin/sh
# aarch64-check.sh — build the lean `shu` for aarch64 and run it (v0.12.2).
#
# aarch64 is not a release target: release.yml builds x86_64-linux and nothing
# here changes that. The gate exists because the same source runs there, and a
# fault that x86_64 hides can be plain on it. From v0.9.5 to v0.12.1 _proc_sort
# wrote 8 bytes past a local buffer. On x86_64 every suite passed; on aarch64
# those bytes are the loop counter, and `shu -p` spun for ever before its first
# table row. A build alone would not have shown it, so this runs two things:
#
#   · the whole monitor unit suite, as an aarch64 program;
#   · `shu -p --sort pid --rows 5`, which must end, exit 0 and print five rows in
#     ascending pid order. `timeout` is what turns a spin into a failure.
#
# Needs /usr/bin/qemu-aarch64 (Debian/Ubuntu: qemu-user), which is also where
# `cyrius test --aarch64` looks for it. A missing emulator is a failure: a gate
# that skips says nothing.
#
# ci.yml and scripts/check.sh both run this file. Usage: sh scripts/aarch64-check.sh

set -u
QEMU=/usr/bin/qemu-aarch64
BIN=build/shu-aarch64
OUT=build/aarch64-snapshot.txt

die() { echo "aarch64-check: FAIL — $1"; exit 1; }

[ -x "$QEMU" ] || die "$QEMU is not installed (package qemu-user)"
mkdir -p build
cyrius build --aarch64 src/main.cyr "$BIN" || die "the lean build does not compile for aarch64"
cyrius test --aarch64 tests/chakshu.tcyr   || die "the monitor suite fails on aarch64"

timeout 60 "$QEMU" "$BIN" -p --sort pid --rows 5 > "$OUT"
rc=$?
[ "$rc" -eq 0 ] || { cat "$OUT"; die "shu -p exited $rc on aarch64 (124 = it never ended)"; }
awk '
  /^    PID USER      S  CPU%  MEM% CMD$/ { header = 1; next }
  header { rows++; if ($1 + 0 <= last + 0) unsorted = 1; last = $1 }
  END { exit !(header && rows == 5 && !unsorted) }' "$OUT" \
    || { cat "$OUT"; die "shu -p did not print five rows in ascending pid order"; }
rm -f "$OUT"
echo "aarch64-check: OK — suite and shu -p run under $QEMU"
