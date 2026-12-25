#!/bin/sh
# bigbuf-check.sh — CLAUDE.md "heap-allocate large data", threshold 64 KiB.
#
# Element size in Cyrius depends on scope, so there are two rules, told apart by
# column 1 (`var` at the start of a line is module scope, indented is a local):
#   module-scope   `var X[N]`  -> N x 8 bytes (.bss)
#   function-local `var X[N]`  -> N x 1 byte  (stack)
# One x8 rule for both would flag legitimate stack buffers; one x1 rule for both
# was 8 times too lenient for globals (R20, v0.7.13).
#
# N may be a number or a `const NAME = <number>;` from the scanned files (src/
# has such sizes since v0.12.2). Cyrius also takes an enum constant and a constant
# expression; those are not read here. A size this script cannot read is a finding,
# not a pass.
#
# Escape hatch: a line carrying `# bigbuf-ok:` plus a reason is skipped, so a
# deliberate exception stays visible in the diff.
#
# ci.yml and scripts/check.sh both run this file, so the two cannot drift.
# Usage: sh scripts/bigbuf-check.sh [file.cyr ...]    (default: src/*.cyr)

set -u
[ $# -gt 0 ] || set -- src/*.cyr

awk '
  pass == 1 {
    if ($0 ~ /^const [A-Za-z_][A-Za-z0-9_]* *= *[0-9]+ *;/) {
      s = $0; sub(/^const /, "", s)
      name = s; sub(/ *=.*/, "", name)
      val = s;  sub(/^[^=]*= */, "", val); sub(/ *;.*/, "", val)
      size[name] = val + 0
    }
    next
  }
  !/^[ \t]*var [A-Za-z_][A-Za-z0-9_]*\[[^]]+\]/ { next }
  { seen++ }
  /bigbuf-ok:/ { next }
  {
    match($0, /\[[^]]+\]/); s = substr($0, RSTART + 1, RLENGTH - 2)
    if (s ~ /^[0-9]+$/) n = s + 0
    else if (s in size) n = size[s]
    else { print FILENAME ":" FNR ": cannot read the array size \"" s "\": " $0; bad = 1; next }
    if ($0 ~ /^var /) {
      if (n * 8 >= 65536) { print FILENAME ":" FNR ": large module-scope buffer (" n " elems = " n * 8 " bytes): " $0; bad = 1 }
    } else if (n >= 65536) { print FILENAME ":" FNR ": large stack buffer (" n " bytes): " $0; bad = 1 }
  }
  END {
    if (!seen) { print "bigbuf-check: no array declaration found — the scan is dead"; exit 1 }
    if (bad) exit 1
    print "bigbuf-check: OK — " seen " arrays, no unmarked one of 64 KiB or more"
  }' pass=1 "$@" pass=2 "$@"
