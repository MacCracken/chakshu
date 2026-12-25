# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.12.2] — 2026-12-24 — cyrius 6.7.24, and the process table on aarch64

A patch. The toolchain moves to cyrius 6.7.24, the last 6.7 release, and the git dependencies move
with it. Two faults of chakshu's own are repaired: the process sort on aarch64, and the `?` overlay
of `shu-ai`, which could not be left while the gateway was silent. On x86_64 Linux no flag changes,
and five things that a user can see do, all described below:
- the `gpu:` line can list accelerators that it missed;
- three flags name a very low number as a bad number, not as a missing one;
- `shu` runs where it cannot open `/proc/self/cmdline`. It used to exit 1 there;
- in `shu-ai`, `Esc`, `q` and SIGTERM end the `?` overlay while the model is still loading, and the
  overlay ends by itself once the answer is complete;
- `shu-ai --explain` gives up on a gateway that has sent nothing for ten minutes.

### Fixed

#### On aarch64, the process table never appeared

`shu -p` printed every header line and then used 100 % of a core without ever printing the table;
the TUI has the same sort in it. This was on the roadmap since v0.11.0, when it was seen on a
Raspberry Pi 4.

- **Cause:** `_proc_sort` (`src/processes.cyr`) lifts one record at a time into a local buffer. The
  record grew from 48 to 56 bytes at v0.9.5, for the USER column, and the buffer stayed at 48. Each
  lift wrote the uid 8 bytes past its end. On aarch64 those bytes are the sort's loop counter, and
  the uid is -1 unless the sort is by user, so the sort started over for ever.
- **On x86_64** the same write landed on bytes that nothing read again, in every build tested. The
  tables there were right.
- **Repair:** the buffer is `var tmp[PROC_REC_SIZE]`, and `PROC_REC_SIZE` is a `const`. The size
  stood in the source as two separate numbers, which is how the two came apart. `src/watch.cyr`
  sized a buffer and its record with two numbers as well, equal ones; they share a `const` now.
  The other local buffers were read against their use; none is too small.
- **aarch64 is still not a release target.** This was proven under qemu, not on a board.

#### `shu-ai`: the `?` overlay could not be left while the gateway was silent

The overlay looked at the keyboard and at SIGTERM only when a piece of the answer arrived, and it
took the end of the connection for the end of the answer.

- **While a model was still loading**, `Esc`, `q` and SIGTERM did nothing until its first word. This
  is what v0.12.1 does with hoosh 3.0.2 and a provider that takes its time.
- **With a gateway that keeps the connection open after the answer**, the whole answer stood on the
  screen without `[any key to close]`, and neither a key nor SIGTERM ended the program. hoosh closes
  the connection. The new sandhi would have made this common with other gateways; see its request
  header below.
- **Repair:** the answer ends at its `[DONE]` event, and the overlay looks for `Esc`, `q` and
  SIGTERM ten times a second while nothing arrives. If it is left before the first word, it says
  `cancelled.`
- **What stays:** until the gateway has sent the head of its reply, no key is heard. hoosh sends the
  head at once. With a gateway that does not, the overlay ends after ten minutes. One that sends no
  `[DONE]` and does not close holds the overlay until `Esc`, `q` or SIGTERM, or until ten minutes of
  silence.
- This was not run on AGNOS. By the standard library's source, the look in a silence needs agnos
  1.57.18 or later there.

#### `shu-ai --explain` waited for ever for a gateway that had gone silent

It now gives up after ten minutes without a byte. It says so, prints the context as it does for an
unreachable gateway, and exits 1. Ten minutes is twice what hoosh gives a silent provider. On AGNOS
the standard library's sockets give up after 30 seconds, and that stays. By the source, `--explain`
said "unreachable" there and now names the silence; it was not run.

#### A number below the 64-bit range is reported as a bad number

`--rows -99999999999999999999` said "`--rows` requires N", as if the value were missing. It now says
that the value "is not a valid number", as it already did for a number above the range. The same
goes for `--pid` and `--explain`, and for the lowest 64-bit number itself. The exit code was 2 and
stays 2. The repair is cmdit 1.5.3's.

### Changed — cyrius `6.7.18` → `6.7.24` (both manifests)

The language asked for no change in chakshu's source. The standard library's copies of the libraries
that chakshu uses moved too: sandhi 1.13.7 → 1.14.10, sakshi 2.5.10 → 2.7.1, bayan 1.11.1 → 1.11.7.
The eight sandhi functions that v0.12.1's `src/ai.cyr` called keep their signatures.

**`shu-ai` sends a new request header.** sandhi now writes `Connection: close, TE` where it wrote
`Connection: close`. A server that compares the header with the bare word `close` no longer
recognises it and keeps the connection open. Python's `http.server` is one.

- The `?` overlay does not depend on the close any more, by the repair above.
- `--explain` is the same for a reply that gives its length or is chunked, as HTTP/1.1 asks of a
  connection that stays open. When such a server sends a reply with neither, nothing marks its end:
  v0.12.1 printed the answer, or named the bad status, at once; v0.12.2 waits its ten minutes and
  reports silence.

**On Linux `shu` no longer needs `/proc` to read its command line and environment.** Since cyrius
6.7.21 the standard library takes both from the process's own initial stack. Where `/proc` is not
mounted, or no file descriptor is free, v0.12.1 answered every command line tried with "cannot read
the command line" and exit 1. `--version` and `--help` now answer there, and a usage error exits 2
again. `-p` prints what it can without `/proc`: no memory figures, `n/a` for the rates, and no rows.

### Changed — dependencies

| dep | was | now | why this tag |
|---|---|---|---|
| darshana | 1.7.0 | **1.8.1** | latest |
| mihi | 1.3.2 | **1.4.0** | latest |
| ai-hwaccel | 2.5.5 | **2.6.0** | mihi 1.4.0's own pin (the tracking rule); also latest |
| cmdit | 1.5.0 | **1.5.3** | latest |
| niyama (`ai/`) | 1.1.0 | **1.2.3** | what 6.7.24 ships, byte-identical (`cmp`); 1.2.4 is the latest |
| bayan (`ai/`) | 1.11.1 | — | block removed, see below |

Both lockfiles were written again from an empty `lib/`.

**What it changes on AGNOS:**

- **The TUI follows the size of a terminal emulator's window** (darshana 1.8.0), once the emulator
  has set one. Until then it gets the console's grid, as before. darshana 1.8.0 needs cyrius 6.7.22
  or later for its AGNOS build, so the pin had to move first.
- **The `gpu:` line can appear.** mihi 1.4.0 asks the AGNOS kernel for its GPU, and `shu` prints the
  name and the memory size. AGNOS publishes no busy, VRAM-use or temperature reading. No AGNOS
  machine with a GPU has run this yet: under QEMU the kernel reports none, and the line is left out.

**What it changes on Linux:**

- **The `gpu:` line can list more accelerators** (ai-hwaccel 2.6.0). None of it was seen on real
  hardware; it was checked with a made-up PCI list and made-up device nodes.
  - Groq cards are found on the PCI bus, and each gets an entry, with or without a driver. v0.12.1
    printed one entry for any number of cards, and only if `/dev` had a `groq*` node. With two cards
    added to the PCI list, v0.12.2 ends the line with `, Groq LPU (230 MiB), Groq LPU (230 MiB)`
    where v0.12.1 shows nothing of them.
  - Samsung and MediaTek NPUs are also found under `/dev/vertex10`, and under `/dev/apusys` or
    `/dev/mdlactl`. Of the old names in `/dev`, only `samsung_npu0` and `mtk_mdla0` still count.
- **By its changelog, mihi 1.4.0's GPU probe no longer powers up a second GPU that is switched off.**
  chakshu then reads DRM sysfs itself for the live figures. Neither was tested here on a machine with
  such a GPU.

**`[deps.bayan]` is gone from `ai/cyrius.cyml`.** `cyrius deps` keeps the toolchain's own
`lib/bayan.cyr`, so the block chose no bytes, and every resolve printed `refusing to overwrite stdlib
leaf 'bayan'`. The binary has the same size without it.

### Tests

- **`tests/chakshu.tcyr` 370 → 410:**
  - a group that sorts a small table by each of the five keys, and checks the order, that every row
    keeps its name and uid, and that nothing outside the table is written. With the old 48-byte
    buffer it crashes on aarch64. On x86_64 it passes even so, which is why it now runs on aarch64
    too;
  - `--rows` with a number below the 64-bit range.
- **`scripts/aarch64-check.sh`, new, in CI and in `check.sh`:** builds the lean `shu` for aarch64,
  runs the unit suite, and runs `shu -p`, which must end within a minute with a header and five
  sorted rows. It needs `qemu-aarch64` (Debian and Ubuntu: `qemu-user`).
- **`scripts/bigbuf-check.sh`, new:** the 64 KiB large-buffer gate was two copies, in `ci.yml` and in
  `check.sh`, and both skipped an array whose size is a name. It is one script now and reads `const`
  sizes. A size it cannot read is a finding.
- **`tests/integration_smoke.py` failed on a busy machine**, on a correct `shu`. The program did not
  change for it.
  - Scenario 5 typed `n` a fixed time after `k`. Opening the kill confirm discards keys that are
    already waiting, so an early `n` was lost: three of four runs at v0.12.1 failed there. It now
    waits until the prompt is on the screen, and so do the other scenarios that answer one.
  - Scenario 16 takes the reader away and expects the teardown to be cut off, not a frame. It did not
    wait for the end of the first frame. On a processor shared with twelve busy loops it failed 6
    times of 8 and now 0 of 8; it still fails every time with the teardown order that it is there to
    catch.
- **`ai/tests/chakshu-ai.tcyr` 53 → 69:** a stream ends at `[DONE]`, and not at a delta with that
  text; both calls give up on a gateway that takes the request and never answers. It also builds
  without its three `undefined function` warnings.
- **`tests/hoosh_stub_smoke.py` drives the `?` overlay too**, in a PTY, against a gateway that never
  closes a streamed reply: a whole answer, `Esc` in the middle of one, `Esc`, `q` and SIGTERM in a
  silence, and a 404. With v0.12.1's `shu-ai` four of the six fail. The stub's 404 had no
  `Content-Length`, which leaves a client waiting; it has one now.
- Both unit suites end through `SYS_EXIT` instead of a literal 60, which is not `exit` on AGNOS.

### Sizes

The middle column is v0.12.1's source and dependencies, with only the toolchain moved.

| binary | v0.12.1 (6.7.18) | toolchain only | v0.12.2 |
|---|---:|---:|---:|
| lean `shu`, DCE'd (**shipped**) | 487,912 | 267,000 | **275,296** |
| lean `shu` | 791,016 | 521,496 | 542,936 |
| `shu-ai`, DCE'd (**shipped**) | 1,764,744 | — | **922,440** |
| `shu-ai` | 3,378,568 | — | 2,751,344 |
| `shu`, AGNOS | 801,776 | — | 551,208 |
| `shu-ai`, AGNOS | 3,346,952 | — | 2,742,928 |
| `shu`, aarch64 (not shipped) | 934,168 | — | 682,240 |

The plain lean build is inside the 768 KB target again, and so is the aarch64 one.

### Speed

The shipped lean builds of v0.12.1 and v0.12.2, in alternating runs on a busy 16-core machine with
about 900 processes. Lowest of seven rounds, and of two 20-second runs for the TUI:

| CPU time | v0.12.1 | v0.12.2 |
|---|---:|---:|
| `shu -p` | 43.0 ms | 37.5 ms |
| `shu -p --sort user` | 115.5 ms | 76.5 ms |
| TUI at 4 Hz | 8.70 % of a core | 6.94 % of a core |

These compare the two builds with each other. They are not the design-spec §8 figures, which are
still v0.9.6's (`docs/benchmarks.md`).

### Documentation

- **Load average on AGNOS was listed as blocked upstream. It is not:** agnos keeps no load average
  by policy, and points to a tally in userland. The roadmap and `state.md` say so now.
- **`docs/cli-contract.md`** describes the `gpu:` line as it is printed: one entry for each
  accelerator, with live figures only for a card whose driver publishes a busy percentage, and the
  memory size for every other one. That rule is not new; the contract did not state it. It also names
  the limit on a gateway's silence, and when `Esc` is heard in the `?` overlay.
- **`src/gpu.cyr`'s header** said that ai-hwaccel reads no live GPU values at all. It does read some,
  while it detects a card. mihi does not pass them on, which is why chakshu reads DRM sysfs itself.
- **Sizes and versions brought up to date** in `README.md`, `docs/benchmarks.md` and
  `docs/design-spec.md`. The README still named 664 KB for the lean binary and cyrius 6.5.41.
- **`CONTRIBUTING.md` and `CLAUDE.md`** named cyrius 5.9.32, the compiler's old name and old test
  counts.

### Warnings

- **Lean build:** the ten `undefined function 'bayan_json_v_*'` warnings stay. They are ai-hwaccel
  2.6.0's, on a path that nothing here calls.
- **AI build:** the `refusing to overwrite` notice is gone. The four expected `nolibc.cyr`
  redefinitions stay.

### Verified

- `scripts/check.sh` **24 / 24**: monitor 410 and AI 69, the monitor suite and `shu -p` on aarch64
  under qemu, PTY 19 / 19 against both `shu` and the DCE'd `shu`, the with-logs privacy smoke, the
  hoosh-stub smoke, and no-libc for both binaries.
- `release.yml`'s build steps, by hand: both DCE'd binaries pass the smoke test, and the DCE'd
  `shu-ai` also passes the with-logs and hoosh-stub smokes.
- `tests/agnos_qemu.py` **37 / 37** on agnos 1.58.2, `-smp 4`. The machine was too busy for the
  harness's 40-second wait for the boot, so this run used KVM and a longer wait.
- On aarch64 under qemu, `scripts/smoke.sh` and the whole PTY suite passed as well, once each. They
  are not in CI there.
- 71 command lines on the shipped lean builds of v0.12.1 and v0.12.2: exit codes the same in all of
  them, and output the same but for the live readings of `-p` and the message for a very low number,
  which six of the lines ask for. Without `/proc`, six more: v0.12.1 exits 1 on each, v0.12.2 as it
  does elsewhere.
- 75 command lines on the shipped `shu-ai` builds of v0.12.1 and v0.12.2, with no gateway listening:
  exit codes the same in all of them, and output the same but for live readings and, on four of
  them, the message for a very low number.
- Both shipped `shu-ai` builds against a scripted gateway that closes the connection after each
  reply, 11 kinds of reply for `--explain` and 10 for the `?` overlay, and against a closed port: the
  two end the same way. Against hoosh 3.0.2 with a stand-in provider they give the same answers, and
  differ on `Esc` and SIGTERM in a silence as described above.
- The ten-minute limit itself was not waited out: a unit test shortens it to 0.3 seconds, and a build
  with 3 seconds showed `--explain`'s message and exit 1, and ended a `?` overlay whose gateway sent
  words, no `[DONE]`, and nothing more.

Not run: a manual TUI session, and any aarch64 or AGNOS hardware.

## [0.12.1] — 2026-10-31 — what the 1.0 freeze would have locked in

A patch, corrective only. It fixes four defects in output the v1.0 contract freezes, or in the
render path beside it:
- the PID column was too narrow for 7-digit pids;
- `-p` had lines ending in whitespace;
- clipped text could stop in the middle of a UTF-8 character;
- on AGNOS, a TUI whose stdin is a pipe took over the console.

Each one has a test that fails against v0.12.0.

### Fixed — what the 1.0 freeze would have locked in

#### `-p`'s PID column is 7 wide, and so is the TUI's

It was 6. Linux's largest possible pid (`PID_MAX_LIMIT`, 4,194,304 on 64-bit) has 7 digits, and a pid
past 999,999 pushed its whole row one column right of the header. That was seen on this box at v0.11.1.
The field is now 7 wide in `-p` and the TUI, which holds every pid Linux can issue. The header stays
one fixed string for the line contract, and USER starts in column 9 on every line.

⚠ **Visible change:** the `-p` header gains a leading space (`    PID USER …`). A parser that
matched it with three leading spaces must match four.

#### `-p`'s `disk:` and `net:` lines no longer end in whitespace

A two-space separator was written after every device, the last one included. It now goes before
each device after the first. Both lines are also written lazily, so a device set that changed
entirely between the two samples emits no line instead of a bare `disk: `. They were the only `-p`
lines that ended in whitespace.

#### No render-side clip ends inside a UTF-8 character

The TUI's CMD column and the focus panel cut cmdlines by **bytes**. A multi-byte character at the
cut left its lead byte at the end of the row, right before the clear-to-end-of-line escape. A
terminal draws that as a replacement glyph, or holds it while waiting for the rest and loses what
follows. PTY scenario 17 caught v0.12.0 writing `F0 9F 98 1B`.

- **`utf8_cut_len` (`src/proc.cyr`)** is now the one cut. It gives back a sequence the cut would
  split, bounded at 3 bytes.
- **Sites moved onto it:**
  - the TUI's CMD column, its kernel-thread comm, the focus panel's cmdline and its USER column,
    which had no protection;
  - `-p`'s USER column, which had none either;
  - the `--watch` panel and the AI overlay, which each had their own copy.
- **Still bytes, not display columns.** A CJK row can under-fill the line, but it can never
  overflow it.

#### On AGNOS, the TUI refuses a stdin that is not a terminal, as on Linux

Linux's TUI gate is `tty_raw(0)`: `shu < /dev/null` exits 1 with "stdin is not a TTY (use -p for
plain mode)". On AGNOS, keys come from `kbscan#42` whatever fd 0 is, so the entry never looked at
stdin. The second stage of `shu -p | shu` took the console over. It now asks darshana's `tty_isatty(0)`
and gives the Linux message.

- **Only where the answer is per fd:** agnos ≥ 1.57.13, through `fd_kind#111`. On an older kernel
  `tty_isatty` answers about the console, so the check is skipped and the entry behaves as before.
- **stdout is not checked**, on either platform. `shu | head` is supported (PTY scenario 15).
- ⚠ **This corrects the roadmap item** it came from, which said to check stdout.

### Tests

- **`tests/chakshu.tcyr` 357 → 370:** a `utf8_cut_len` group covering 2-, 3- and 4-byte
  characters, cuts on and off boundaries, no room, a negative room, and a malformed run (the bound
  of 3).
- **`scripts/smoke.sh`:**
  - the header pattern is now 7 wide;
  - a gate that no `-p` line above the table ends in whitespace;
  - a gate that every row aligns to the header. It fails closed: no header, a header with USER
    elsewhere, or no rows is an error.
  - the same alignment for a **real 7-digit pid**, made in a private pid namespace
    (`unshare -Urpf`, with `ns_last_pid` written by the namespace's own root).
- **`tests/integration_smoke.py` 16 → 19 scenarios:**
  - 17 and 18 start a probe whose cmdline puts a 4-byte character across the table's and the focus
    panel's cut points, and require the TUI's whole output to be well-formed UTF-8;
  - 19 draws a 7-digit pid row in the TUI, in a pid namespace.
- **`tests/agnos_qemu.py` scenario 7:** `shu -p | shu` on a real kernel, with `|` added to the
  harness's key map. The second stage must say "stdin is not a TTY" and never enter the alt screen.
- **Each new gate was run against a v0.12.0 build and fails there.** One did not at first:
  - scenario 17's first probe used a 3-byte character, which happened to land on a boundary at
    v0.12.0's cut (49 bytes, before the PID column widened);
  - no 3-byte character can straddle 48, 49 and 71 at once, because three consecutive residues
    mod 3 include 0;
  - a 4-byte one can, so the probe uses U+1F600.
- **The pid-namespace cases skip, not fail,** where unprivileged user namespaces are refused, as on
  some CI runners. Their probe tests the `ns_last_pid` write as well as `unshare`, so a runner that
  allows one but not the other also skips. The PTY summary now says what it skipped
  (`PASS (18/19, 1 skipped: scenario 19)`). The skip path was run with a stand-in `unshare` that
  refuses. The fail-closed alignment gate runs everywhere.

### Verified

- `scripts/check.sh` 23 / 23. PTY 19 / 19, against both `shu` and the DCE'd `shu`.
- `tests/agnos_qemu.py` **37 / 37** on agnos 1.57.14. The v0.12.0 AGNOS build fails both of
  scenario 7's checks: its second stage entered the alt screen and took the console.
- Sizes: the shipped lean binary is 487,912 B (+4,096, one page), and the plain one is unchanged at
  791,016 B.

Not run: a manual TUI session.

## [0.12.0] — 2026-10-31 — the CLI on cmdit, every contract question decided

A minor, because it changes the command surface on purpose, before the 1.0 freeze makes each change
a semver event. The parser moves onto cmdit 1.5.0, and all ten open questions in
`docs/cli-contract.md` are decided. The roadmap to 1.0 is also re-planned after a gap audit. Monitor
output is unchanged: `-p`, the TUI and `--watch` render as in v0.11.1.

### Changed — the command line moves onto cmdit 1.5.0, and every contract question is decided

The CLI questions (`docs/cli-contract.md` Q1–Q10) were each decided as the roadmap recommended,
and cmdit is how they are implemented.

**What a user notices:**

| Was | Now |
|---|---|
| `shu --watch PATH` | `shu --watch --watch-path PATH`. The old form exits 2 and names the new flag (Q1) |
| `--` was an unknown flag | `--` ends the options (Q2) |
| `--sort=mem` was an unknown flag | every value flag takes `--flag=value` (Q3) |
| `-p` only | `-p` or `--plain` (Q4) |
| `--top N` | `--rows N`; `--top` still works as an alias (Q5) |
| `--explain` exited 0 when hoosh could not answer | exits 1, after printing the redacted context as before (Q6) |
| `-p --rate 5`, `-p --color always`, `-p --theme light`, `--explain 1 -p` were silent no-ops | exit 2: a flag the chosen mode does not use is an error (Q7) |
| on the lean `shu`, `--explain 1` exited 1 | exits 2, like `--with-logs` (Q8) |
| `--top 5x` ran as `--top 5`; `--top 99999999999999999999` wrapped | both exit 2 |
| `--pid 99999 --help` exited 1 ("no such process") | prints help: the probe runs only once the TUI is the chosen mode |

Q9 (a repeated flag keeps its last value) and Q10 (enum values are case-sensitive) record the
behaviour that already shipped. Three messages changed wording:
- a bare word says `unexpected argument: foo`, not `unknown flag: foo`;
- `--sort --top 5` says `--sort requires a value`, not `unknown key '--top'`, because a value that
  looks like a flag is no longer taken as one;
- the `--watch` "cannot read" hint names `--watch-path`.

**How it is built.**
- **`src/cli_parse.cyr` (new)** registers every flag on cmdit, turns cmdit's errors into chakshu's
  messages and applies the mode rules. It is **pure**: it reads only the argv it is handed, so the
  unit suite drives it with synthetic argv. Every message that existed before keeps its wording,
  with the flag named as the user typed it (`--top` or `--rows`, `-p` or `--plain`).
- **Text the user typed is now sanitized before it is echoed** (`tty_sanitize_buf`, as every other
  untrusted-text path has been since v0.11.0) and capped at 128 bytes. Until now `--sort
  $'\e[31m'` put the escape sequence on stderr raw.
- **`src/cli.cyr`** keeps `print_help` / `print_version` (stdout, `Usage: shu`) and becomes a
  dispatcher. It is the only place that is not pure: the `--pid` existence probe, and the AI calls.
- **`CHAKSHU_WATCH_PATH` is deliberately not a `cmdit_env` fallback.** `cmdit_seen` counts an
  env-set value as given, which would have made `CHAKSHU_WATCH_PATH=… shu -p` a Q7 error. The
  fallback stays in `watch_resolve_path`.
- **`ai_build()`** (1 in `src/ai.cyr`, 0 in `src/ai_stub.cyr`) tells the parser which binary it is
  in. The pre-scan that resolved `--with-logs` before the main loop is gone.
- **`[deps.cmdit] tag = "1.5.0"`** in both manifests. Its sidecar names `args alloc string io`,
  all already in both stdlib lists.

**Tests.**
- **`tests/chakshu.tcyr` 208 → 357 assertions**, in five `cli_parse` groups: modes and defaults,
  values, malformed input, one mode per run, and the AI-only flags on the lean build.
- **Mutation-checked, 11 / 11 caught.** Planted one at a time:
  - no flag-shaped-value refusal;
  - a wrong `--color` mapping;
  - `-p` accepting `--rate`;
  - help honoured before `--rate` is validated, both deleted and reordered;
  - positionals accepted;
  - lean `--explain` allowed;
  - echoed text not sanitized;
  - a flag always named by its first spelling;
  - the `--top` alias dropped;
  - the `--rows` range dropped.
- **`scripts/smoke.sh`** moves its `--watch` calls to `--watch-path` and adds a v0.12.0 block for
  the rules only the whole binary can show: help beating the `--pid` probe, the probe still running
  for the TUI, Q8 (build-aware), Q7 on `-p`, `--`, attached values with `--plain` / `--rows`, and
  `--top 5x`. Each new gate fails against v0.11.1. `tests/integration_smoke.py`'s `--watch`
  scenario uses `--watch-path`.
- **Identity bar** against a v0.11.1 build: 68 invocations of the lean `shu` and 9 of `shu-ai`,
  comparing stdout, stderr and exit status. 38 lean invocations are byte-identical. Every
  difference is a row of the table above or one of the three wording changes.

**Sizes.**

| binary | v0.11.1 | now |
|---|---:|---:|
| lean `shu`, DCE'd (**shipped**) | 458,520 | **483,816** |
| lean `shu`, plain | 728,856 | 791,016 |
| `shu-ai`, DCE'd (**shipped**) | 1,735,392 | **1,764,736** |
| `shu`, AGNOS | 739,560 | 801,720 |

- **The shipped lean binary grows 25,296 B**, about the reachable part of cmdit's parser.
- **The plain lean build is now over 768 KB.** It carries all of cmdit's unreachable code
  (completions, verbs), which DCE removes. design-spec §8's target has always been read against the
  shipped (DCE'd) binary; the 0.13.0 §8 pass should say so in the row itself.

**Verified.**
- `scripts/check.sh` 23 / 23.
- Smoke passes against `shu`, `shu-ai` and the DCE'd `shu-ai`, and the with-logs and hoosh-stub
  smokes pass against the DCE'd `shu-ai`.
- `tests/agnos_qemu.py` 35 / 35 on agnos 1.57.14. On AGNOS the argv now reaches the parser through
  `cmdit_argv`; `run /bin/shu -p` and the bare TUI both parse as before. The harness passes no
  malformed argument, so AGNOS error paths are covered only by the shared unit suite.

Not run: a manual TUI session.

### Changed — docs: the roadmap to v1.0, re-planned after a gap audit

No code change.

- **`docs/development/roadmap.md` rewritten.** It now proposes four cuts to v1.0:
  - **0.12.0** puts the CLI on cmdit 1.5.0 and decides every contract question;
  - **0.12.1** fixes what the freeze would lock in;
  - **0.13.0** defines and re-measures §8, files a delta security audit, adds the required root
    files and ships AGNOS release artifacts;
  - **1.0.0** freezes the contract and ships.

  The cmdit plan is re-filed against 1.5.0. cmdit 1.3.3 – 1.3.6 closed four of the gaps the
  2026-10-14 plan listed: echoing the bad token, help on stdout, long-flag aliases, and refusing a
  flag-shaped value. The 1.0 decision block is replaced by a re-read of the AGNOS premise. Two of
  its three blockers were struck long ago, and the base ISO's deferral of hoosh is a new
  constraint. Shipped-release history moves out of the roadmap to a short milestones table.
- **Gaps found by the audit, now scheduled:**
  - `-p`'s PID column overflows at 7 digits;
  - `-p`'s `disk:` / `net:` lines end in trailing whitespace;
  - the TUI clips cmdlines by bytes, so it can cut a UTF-8 character in half;
  - `--top 5x` is accepted as 5, and an overflowing `--top` wraps;
  - `--pid N --help` exits 1 instead of printing help;
  - the lean build's two AI-only flags exit with different codes;
  - `SECURITY.md` and `CODE_OF_CONDUCT.md` are missing;
  - `release.yml` ships no AGNOS binary.
- **`docs/cli-contract.md`:**
  - three open questions added: Q8 (the AI-only flags' exit code), Q9 (a repeated flag) and Q10
    (enum case);
  - `--explain 1 -p` added to Q7;
  - `--color` and `--theme` marked as applying to `--watch`, which they always have;
  - the no-procfs paragraph, which still described AGNOS before v0.9.8, rewritten;
  - corrected: `with_logs_smoke.py` reads the printed context, not the exit status.
- **`docs/design-spec.md`:** §3 and §7 said `--rate` was integer 1–10 and §7 lacked `--sort user`.
  Fractional rates shipped at v0.9.4, so the "open decision" block is marked resolved. §8 said the
  1 Hz CPU budget was "met"; benchmarks.md has recorded it as missed since v0.9.6. The binary-size
  row now gives v0.11.1's size.
- **`docs/development/state.md`:** the milestone, next-milestone and perf rows now agree with the
  roadmap and benchmarks.md. The perf row had quoted v0.9.4's 0.500 % against benchmarks.md's
  0.600 %.
- **`CLAUDE.md`:** the first-party standards link pointed at a path that does not exist.

## [0.11.1] — 2026-10-31 — cyrius 6.7.18, and every dependency at its latest

A patch: the toolchain and every git dependency move to their latest releases. No chakshu logic
changed. Two comments in `src/tui.cyr` are corrected because darshana 1.5.0 made them false. On
Linux the output is unchanged. On AGNOS ≥ 1.57.13, three behaviours change through darshana (below).

### Changed — cyrius `6.7.9` → `6.7.18` (both manifests)

These are patch releases inside the 6.7 language minor, and chakshu's source needed no change. The
folds chakshu consumes moved with the toolchain:

- **sandhi 1.10.9 → 1.13.7**, the hoosh transport. The nine sandhi functions `src/ai.cyr` calls have
  the same signature in both folds (diffed). The hoosh-stub smoke passes against both the plain and
  the DCE'd `shu-ai`. 1.13.7 carries the CYRIUS-2026-0044 fix (HPACK / HTTP/2 header-list bounds).
- **sakshi 2.5.8 → 2.5.10.**
- **bayan 1.5.13 → 1.11.1.**
- **niyama stays 1.1.0.**

Both lockfiles were regenerated from empty (`rm -rf lib cyrius.lock && cyrius deps`, at the root and
in `ai/`). That also dropped stale entries the old locks still carried: darshana 1.1.1, bayan 1.5.5
and niyama 1.0.10.

### Changed — dependencies

| dep | was | now | why this tag |
|---|---|---|---|
| darshana | 1.3.0 | **1.7.0** | latest |
| mihi | 1.2.6 | **1.3.2** | latest |
| ai-hwaccel | 2.3.22 | **2.5.5** | mihi 1.3.2's own pin (the tracking rule); also latest |
| bayan (`ai/`) | 1.5.13 | **1.11.1** | what 6.7.18 folds, byte-identical (`cmp`); also latest |
| niyama (`ai/`) | 1.1.0 | 1.1.0 | already latest, and what 6.7.18 folds (`cmp`) |

The dependency sidecars were unioned and diffed against both `[deps].stdlib` lists. ai-hwaccel
2.5.5's sidecar newly names `atomic` and `sync`. Both were already vendored transitively: the lean
`lib/` file set is identical before and after. The AI `lib/` gains `math.cyr`, which bayan 1.11.1's
JSON float parsing pulls in.

**darshana 1.4.0 – 1.7.0 add four functions on Linux** (`tty_sgr_len`, `tty_sgr_strip_buf`,
`tty_isatty_is_per_fd`, `tty_winsize_px`). chakshu calls none of them. Nothing it does call changed:
the API is frozen and all 20 of darshana's digests are unchanged.

⚠ **darshana 1.5.0 changed the AGNOS arm**, on agnos ≥ 1.57.13 (older kernels keep the 1.4.0
answers):

- `tty_isatty(fd)` now answers about `fd`, not about the console. On AGNOS, `--color auto` with
  stdout on a file or pipe stops emitting colour (`_tui_color_auto`). `--watch` with stdin that is
  not a terminal falls back to the plain dump, as on Linux.
- `tty_flush_input(0)` is now console_mode#110's `CM_FLUSH`. The kill confirm discards keys waiting
  in `kb_buf`, the queue `kbscan#42` reads, where it used to do nothing. The dwell guard stays.
- An AGNOS build of darshana ≥ 1.5.0 needs cyrius ≥ 6.7.11; the 6.7.18 pin satisfies that.

**mihi 1.3.1 / 1.3.2** is a toolchain move and an audit-and-hardening release:

- The read path takes regular files only and opens them `O_NOCTTY`.
- Malformed input returns the error value.
- `mihi_cpu_model` returns null instead of `""` for an empty value. On AGNOS, `mihi_cpu_count`
  returns -1 for a reported 0. Neither reaches chakshu's output: it null-checks the model and prints
  a core count only when it is > 0 (`src/snapshot.cyr`).
- ai-hwaccel 2.5.5 stops reporting a phantom "Google TPU v4" for every `/sys/class/accel` node. It
  now finds Gaudi, Neuron, Cerebras and Graphcore without running a tool. chakshu prints
  `mihi_gpu_name`, not the type, so new accelerators appear by name with no change here.

### Changed — two comments in `src/tui.cyr`

- **The kill-confirm flush** said `tty_flush_input` "returns -1 and does nothing" on AGNOS. It now
  says when it flushes (agnos ≥ 1.57.13, fd 0 the console) and when the dwell guard is the only
  defence.
- **The AGNOS TUI entry** said agnos "has no isatty-equivalent". agnos 1.57.13 has one (`fd_kind#111`).
  The entry still gates on the console grid alone, and adding the isatty check is now on the roadmap.

### Warnings

- **Lean build:** `undefined function 'bayan_json_v_*'` rose from 7 to 10. The new ones come from
  ai-hwaccel 2.5.5's input checks in `profile_from_json`. They are unreachable (no caller outside
  `json_out`), DCE removes them, and mihi 1.3.1 documents them. The roadmap item that expected
  them to clear at this bump is corrected.
- **Lean build:** `large static data` is gone. The toolchain alone removed it: v0.11.0's tree under
  6.7.18 does not print it.
- **Gone from the AI build:** the three `'bayan_json_v_obj_get' is deprecated` warnings (ai-hwaccel
  2.5.5) and the `lib/sigil.cyr` oversized-local warning.
- **Still in the AI build:** the four expected `nolibc.cyr` redefinitions, `refusing to overwrite
  stdlib leaf 'bayan'`, and `large static data (244208 bytes)`.

### Sizes

To separate the toolchain from the deps, v0.11.0's tree was also built under 6.7.18 with its own
dep tags.

| binary | v0.11.0 (6.7.9) | toolchain only | v0.11.1 |
|---|---:|---:|---:|
| lean `shu` | 688,520 | 628,360 | 728,856 |
| lean `shu`, DCE'd (**shipped**) | 434,568 | 374,408 | **458,520** |
| `shu-ai` | 3,222,184 | 3,216,016 | 3,316,448 |
| `shu-ai`, DCE'd (**shipped**) | 1,907,368 | 1,651,344 | **1,735,392** |
| `shu`, AGNOS | 694,904 | — | 739,560 |
| `shu-ai`, AGNOS | 3,190,504 | — | 3,280,688 |

- **darshana 1.7.0 adds 0 B to file size.** Its four new functions are 2,336 B of code, none of it
  reachable from chakshu. The page padding before the data segment absorbs it.
- **mihi 1.3.2 and ai-hwaccel 2.5.5 add the rest:** +100,496 B plain and +84,112 B DCE'd in the
  lean build. mihi's changelog attributes it to ai-hwaccel's added no-exec detectors and audit checks.
- **The shipped lean binary is 458,520 B**, against the < 768 KB target.

### Verified

- `scripts/check.sh` **23 / 23**, run both before and after the version bump. That covers:
  - monitor 208, AI 53;
  - PTY 16 scenarios, against both `shu` and the DCE'd `shu`;
  - the with-logs privacy smoke and the hoosh-stub smoke;
  - no-libc: both binaries static, 0 `NEEDED`.
- The DCE'd `shu-ai` that `release.yml` ships passes smoke, the with-logs privacy smoke and the
  hoosh-stub smoke.
- `tests/agnos_qemu.py` **35 / 35** on agnos 1.57.14, `-smp 4`. That kernel is ≥ 1.57.13, so
  darshana's new AGNOS arm is the code under test. Scenario [5] opens the kill confirm, so it runs
  the new `CM_FLUSH` call, and `n` still cancels. The harness types no keys ahead of the prompt,
  so it cannot show that typeahead is actually discarded.

Not run: a manual TUI session on a real terminal. aarch64 was not re-measured.

## [0.11.0] — 2026-10-12 — cyrius 6.7.9, darshana 1.3.0, and the defects darshana's survey found

A minor: the toolchain moves across the 6.7 **language** minor, darshana moves 1.1.1 → 1.3.0, and
every item in roadmap.md's "Defects found by darshana's consumer survey (2026-10-12)" is closed.
The user-visible changes are all deliberate, and each is gated by a test that fails against v0.10.3:
untrusted text loses its C1 controls (and malformed UTF-8 shows as `?`), `shu | head` no longer
leaves the terminal raw, `?` no longer ends shu on AGNOS, and the TUI now resets SGR on exit.

### Changed — cyrius `6.6.2` → `6.7.9` (both manifests)

**No source change was needed for the language itself.** 6.7.x reserves `const` / `true` / `false`
/ `do` / `dyn` / `trait`, makes `!` a real operator (before 6.7.3 a lone `!` was silently dropped),
refuses `OP=` on a bare `var b[N]`, changes `*p` through narrow pointers (6.7.8), binds unary `-` /
`~` on constants tighter (6.7.9), and fixes a long run of silent miscompiles (6.7.6, 6.7.9). Every
one of those was searched for in `src/`, `ai/`, `tests/` and `ai/tests/`, not assumed: chakshu has
no lone `!`, no `~`, no unary minus on a name, no typed pointer, no compound assignment on an array,
no struct / impl / trait / generic, and no reserved word as an identifier. `loop` is a variable in
`tui_run` and stays legal — it is contextual (a keyword only as `loop {`). So the silent-change
classes have no site here, and the unit suite's 179 pre-existing assertions pass unchanged.

The bump surfaced four repairs, all build configuration or gates rather than code:

1. ⛔ **`ai/cyrius.cyml` would not resolve.** `version = "${file:../VERSION}"` is refused since
   cyrius 6.6.20 — *"the path climbs out with ..; a ${file:} path stays inside the project"*, and a
   symlink is refused the same way. The key is **removed**: the sub-project has no version of its
   own (shu-ai reports `CHAKSHU_VERSION` from `src/cli.cyr`, the same literal as shu, and nothing
   reads the ai package version), so the root `VERSION` stays the one source of truth rather than
   gaining a copy that could drift.
2. ⛔ **`src/nolibc.cyr`'s libssl refusals are now redefinitions, and say so.** cyrius 6.6.9 made
   every stdlib module include what it calls, so `lib/tls.cyr` now includes `lib/fdlopen.cyr`
   itself and the stdlib's four fdlopen entry points are in shu-ai's closure whatever the manifest
   declares. cyrius 6.6.20 binds every call to the LAST definition, and nolibc.cyr is compiled after
   the auto-included stdlib, so its refusals still win — at the cost of four `duplicate fn
   'fdlopen_*' (last definition wins; first defined in lib/fdlopen.cyr)` warnings, which are the
   refusal working and are documented as expected in the file. This is **proven, not inferred**:
   a new AI-suite group asserts `fdlopen_init_full(0)` answers nolibc.cyr's -1 (the stdlib's
   answers -3) and that selecting the libssl backend leaves `tls_available()` at 0. With the
   include removed, three of those assertions fail — and on this box, where a dlopen-helper is
   installed, the libssl backend **really loads**. `scripts/nolibc-check.sh` stops asserting the
   loader-path and dlopen-helper strings absent from shu-ai, because they are now dead bytes of
   lib/fdlopen.cyr there (it still asserts them absent from the lean `shu`), and instead requires all
   four refusals defined and nolibc.cyr included by both `ai/main.cyr` and the AI suite. Both
   binaries are still static: zero `NEEDED`, no program interpreter.
3. **niyama `1.0.10` → `1.1.0` and bayan `1.5.5` → `1.5.13`** (`ai/cyrius.cyml`), so the tags name
   what links again. 6.7.9 folds niyama 1.1.0 and bayan 1.5.13; both tags' `dist/` files are
   byte-identical to the folds (`cmp`). For niyama this is not cosmetic: a different tag makes every
   AI build warn that `./lib/` shadows the version-pinned lib. niyama 1.1.0 changes pcre answers
   only; chakshu uses re2, whose entry points are unchanged, and the redaction tests pass as before.
4. **`src/snapshot.cyr:346` reworded.** cyrlint ≥ 6.6.5 joins a phrase wrapped across comment lines,
   so "…has not / yet taken" read as an untracked "not yet" deferral and failed `check.sh`'s lint
   gate. It was prose; it now says the bail-out "never opens" the sampling window.

Both lockfiles are regenerated (`cyrius deps`). `cyrius build -v` names
`~/.cyrius/versions/6.7.9/bin/cycc`.

**Warnings that remain, each pre-existing or dependency code, none in chakshu's own logic:** the
four nolibc.cyr redefinitions above (expected); `refusing to overwrite stdlib leaf 'bayan'` (AI
build; documented in state.md since v0.9.6); `large static data` (both builds; `_tui_filtered_idx`
is sized to PROC_MAX by the v0.7.13 R5-vs-R11 decision, recorded at its declaration); seven
`undefined function 'bayan_json_v_*'` in the lean build and three `'bayan_json_v_obj_get' is
deprecated` in the AI build, all inside ai-hwaccel 2.3.22 — pinned to mihi's tag, so they clear when
mihi moves (roadmap); and `lib/sigil.cyr:28103` getting static storage for a 256 KiB array local —
stdlib code; 6.6.2 reported the same oversized-local condition as a `note:`.

### Changed — darshana `1.1.1` → `1.3.0`, and chakshu stops hand-rolling what it provides

darshana's API has been frozen since 1.0 and 1.2/1.3 are additive, so the bump itself needed no
change (built and tested before anything below). Then each hand-rolled piece was replaced where
darshana's version is equal or better:

| was | now | bytes on the wire |
|---|---|---|
| 21 SGR escape literals in `src/tui.cyr` (`"\x1b[32m"`, `"\x1b[7m"`, `"\x1b[0m"`, …) | `tty_sgr` / `tty_sgr_buf` / `tty_sgr_reset(_buf)` with `TTY_FG_*` / `TTY_SGR_BOLD` / `TTY_SGR_DIM` / `TTY_SGR_REVERSE`; the palette is codes, not strings | identical — a PTY capture of v0.10.3 and v0.11.0 under `--color always` emits the same SGR set in dark, light and both pid-sorted; scenario 13 gates the theme codes |
| `syscall(SYS_IOCTL, 0, TCFLSH, TCIFLUSH)` behind `#ifndef CYRIUS_TARGET_AGNOS` | `tty_flush_input(0)` — platform-blind; a no-op returning -1 on AGNOS | identical ioctl |
| two hand-sized 128-byte `signalfd_siginfo` reads | `tty_read_signal` | — |
| the `rows > 0 && cols > 0` winsize guard | `tty_winsize_or`, with the current cache as the default | — |
| four control-byte scrub loops | `tty_sanitize_buf` (see Fixed) | changed, deliberately |

The post-v1 roadmap item "promote reverse-video into darshana" is closed: darshana 1.2.0 shipped
`TTY_SGR_REVERSE` for chakshu, cyim and thoth together.

⭐ **Kept, deliberately: key decoding.** The CSI arrow parse in `_tui_read_key` and the AGNOS
kbscan Set-1 decoder in `src/tui_agnos.cyr` stay chakshu's own — darshana's charter is output,
termios and signals, and it will never ship input decoding (owner ruling, 2026-10-12).

### Fixed — C1 control bytes reached the terminal from every untrusted-text path

The comm scrubber (`src/proc.cyr`), the cmdline scrubber (`src/processes.cyr`), the `--with-logs`
log-line scrubber (`src/ai.cyr`) and the `--watch` ring (`src/watch.cyr`) mapped C0 and DEL to `?`
but passed **every byte ≥ 0x80** "so UTF-8 survives". That also passed the 8-bit C1 controls
0x80-0x9F — 0x9B is a one-byte CSI, 0x9D OSC, 0x9C ST — which a Latin-1 terminal acts on raw and a
UTF-8 one acts on as U+009B (`C2 9B`). comm and cmdline are set by any process. All four now use
darshana's `tty_sanitize_buf` in UTF-8 mode: each C1 form becomes ONE `?`, every byte that is not
well-formed UTF-8 becomes `?`, and valid UTF-8 is copied byte for byte. The audit of the paths found
two more, fixed the same way:

- **the AGNOS process name was not scrubbed at all** (`src/proc_agnos.cyr`) — proclist's name is the
  ELF basename, chosen by whoever names the file, and it went to the console raw;
- **the model's own answer was written raw** — `--explain`'s output and every line of the `?`
  overlay. hoosh relays text from a model prompted with process names and cmdlines, a JSON string
  may carry U+0080-U+009F literally, and `_ai_extract_content` passes raw bytes through (a new test
  shows it handing back `C2 9B` and ESC). Both now go through `tty_sanitize_buf` keeping TAB and LF
  (`ai_answer_scrub`, `_ai_overlay_put`, which cuts long lines only at a UTF-8 boundary).

⚠ **Visible change:** a name or argument holding C1 controls, or malformed UTF-8, now shows `?`
where it used to send raw bytes; a comm whose last character the kernel's 15-byte cut split shows
`?` for the orphaned lead byte; a CR in a model answer shows `?` instead of returning the cursor to
column 0 over the line. Valid UTF-8 renders exactly as before.

### Fixed — `shu | head -c 1` left the terminal raw

stdin a TTY and stdout a pipe whose reader leaves: the next frame write raised SIGPIPE, whose
default action killed shu on the spot — raw mode on, alt screen up. SIGPIPE now rides the exit
signalfd (darshana 1.3.0's `TTY_SIGMASK_PIPE`, OR'd into `TTY_SIGMASK_EXIT`; the masks are disjoint,
so the two live signalfds stay disjoint as `tty_close_signalfd` requires). The write fails with
EPIPE, the loop wakes, and the normal teardown runs. The process then ends by the SIGPIPE its own
teardown writes raise once the exit fd's mask is unblocked — the conventional result for a pipeline
writer — with the terminal already restored. PTY scenario 15.

### Fixed — the teardown restored cooked mode AFTER writing to the terminal

`_tui_teardown` wrote cursor-show before `tty_cooked()`, so a teardown write that died of SIGPIPE
(the degraded no-signalfd loop, or a reader that left at exactly the wrong moment) killed shu with
the terminal raw. It now follows darshana 1.1.4's recommended order — `tty_cooked()` first, then
cursor-show, alt-leave and an `SGR 0` reset, and `tty_close_signalfd` last, WINCH before EXIT —
and the epoll fd is closed before the signalfds rather than after. PTY scenario 16 drives exactly
that case (RLIMIT_NOFILE=5 forces the degraded loop) and fails against the old order alone. ⚠
**Visible change:** shu now writes `ESC[0m` after leaving the alt screen.

chakshu spawns no child, so darshana's other 1.1.4 hazard — a child inheriting the signalfd's
block across fork/execve — has no site here (checked: no exec/spawn/fork anywhere in `src/`).

### Fixed — epoll events were misread on aarch64

`tui_run` read the epoll data tag as `load64(&events + 4)` — x86_64's packed `struct epoll_event`.
aarch64 aligns `data` to +8, so the read took four bytes of padding plus the low half of the tag, no
wakeup matched, and every exit signal and resize was handled as a keystroke (the blocking read that
followed then waited for a real key). The read moved to `tui_epoll_data` in the new
`src/tui_event.cyr`, gated per arch as cyim does, and split out so the unit suite can run it: a
real epoll round trip on a pipe, the record pre-filled with junk. It passes on x86_64, under
qemu-aarch64 and on a real Raspberry Pi 4; with the old `+4` read it fails on both aarch64 runs
with `0x25A5A5A5A`. ⚠ aarch64 is still not a supported target — see the roadmap for a pre-existing
aarch64 defect (the process table never renders, at 6.6.2 as at 6.7.9) that keeps this from being
shown end to end there.

### Fixed — `?` ended shu on AGNOS, leaving the console on the alt screen

The overlay's key wait was a raw `syscall(0, …)` — read(2) on Linux, but **EXIT (#0) on agnos**,
where the TUI opens no signalfd and so always took that branch. Pressing `?` in the lean `shu` (or
answering the overlay in `shu-ai`) ended the process immediately; the agnsh prompt came back with
the cursor hidden and the alt screen up. Reproduced under QEMU before the fix. The AGNOS branches of
`_ai_stub_wait_key`, `_ai_overlay_wait_key` and `_ai_stream_check_cancel` now wait on the same
kbscan decoder the TUI loop polls; the Linux paths are unchanged. `tests/agnos_qemu.py` gains
scenario [6] (four checks; three fail against the pre-fix build).

### Tests

- monitor suite **179 → 208**: C1 in comm / cmdline / the watch ring, a comm cut mid-sequence, the
  EXIT|PIPE + WINCH signalfd pair, the epoll tag. Every `[C1]` assertion fails against the v0.10.3
  scrub rule (mutation-checked); so does the epoll test on aarch64 with the old offset.
- AI suite **39 → 53**: model-text sanitization (with the extractor shown passing raw C1 through)
  and the nolibc binding (fails without the include).
- PTY suite **14 → 16** scenarios: [15] reader gone, [16] teardown order — each fails against
  v0.10.3, and each fails alone against a build that reverts only its own fix. Scenario [1] also
  asserts the teardown's write sequence, cursor-show → alt-leave → `SGR 0` (fails on v0.10.3).
- with-logs smoke gains [6], C1 in a log line; it fails against v0.10.3's shu-ai.
- `tests/agnos_qemu.py` **31 → 35** checks.
- ⚠ Two existing gates assumed an idle host and failed on a loaded one, before and after this
  change: smoke's "pid 1 resolves to root" read the default CPU-sorted top 10, and PTY scenario 13
  needed an idle (`I`) kernel thread among the CPU-sorted rows. Both now read a `--sort pid` frame,
  where the low pids are deterministic on every Linux. The assertions are unchanged.

### Sizes

| artifact | 0.10.3 (6.6.2) | 0.11.0 (6.7.9) |
|---|---|---|
| lean `shu`, plain | 612,440 B | 688,520 B |
| lean `shu`, DCE'd — **what release.yml ships** | 399,448 B | 434,568 B |
| AGNOS `shu` | 614,472 B | 694,904 B |
| `shu-ai`, plain | 2,945,944 B | 3,222,184 B |
| `shu-ai`, DCE'd — **what release.yml ships** | 2,945,944 B | **1,907,368 B** |

Decomposed, lean plain: **+67,584 B is the toolchain alone** (the v0.10.3 source with darshana 1.1.1
under 6.7.9 measures 680,024 B), +8,552 B the darshana 1.3.0 bundle, −56 B this release's code. The
shipped lean artifact stays inside design-spec §8's revised < 768 KB. ⭐ **DCE now prunes the AI
build** — it was byte-identical before — so the `shu-ai` download drops by 1.04 MB; the DCE'd
binary passes smoke, the with-logs privacy smoke and the hoosh-stub smoke.

## [0.10.3] - 2026-09-11

### Changed

- **Toolchain `6.6.1` → `6.6.2`.** No source change; the value form needed none.
  Build, tests, and any bench/fuzz/distlib target the repo ships re-verified at the new pin.


## [0.10.2] — 2026-09-08 — a fabricated 59%, caught by running four cores for the first time

### Fixed — pid 0's CPU% was its whole uptime, because `0` is the hashmap's empty-slot sentinel

`MAP_U64_EMPTY` is **0** (cyrius `lib/hashmap.cyr:425`), so key 0 *is* the marker for an unused
slot. `map_u64_set(m, 0, v)` cannot be told apart from an empty slot, and `map_u64_get_or(m, 0, -1)`
returns the slot's **value (0)** rather than the `-1` default — its `load64(ep) != key` guard is
`0 != 0`, which is false.

chakshu keyed its per-process tick baseline by pid. **Linux has no pid 0; AGNOS does** — `kmain` —
so only the AGNOS path was affected, and it failed silently in the worst possible direction: pid 0's
baseline read 0, its delta became its entire cumulative-since-boot tick count, and it rendered a
large, plausible, wrong CPU%. Measured: **59% on a wholly idle 4-core box.**

Keys are now biased by +1, which moves every real pid off the sentinel and costs nothing. Filed with
cyrius as `2026-09-08-map-u64-get-or-ignores-default-for-key-0.md` — the storage restriction is
documented, but `get_or` ignoring its own `default_val` for that one key is a sharp edge that fails
silently with a plausible number, and a one-line guard would close it.

⭐ **What caught it is the point.** The aggregate busy% sums ticks across *all* slots and showed a
delta of exactly **0** for the same window in which pid 0 claimed 59%. Two numbers derived from the
same counter disagreeing is what exposed the bug — neither alone looked wrong. The debug dump read
`pool1=14152 pool2=14554 busy1=325 busy2=325`: a 402-tick window (4 cores × 100 Hz × 1 s, exactly
right) against a numerator that had not moved at all.

### Fixed — the test harness had been single-vCPU the whole time

`tests/agnos_qemu.py` passed **no `-smp` flag**, so every AGNOS test this project has ever run was
single-core — while every multi-core guard it wrote went unexercised.

That is doubly worth recording, because chakshu's v0.10.1 filing to agnos asserted the blindness was
*theirs*: *"invisible in both our harnesses — chakshu's QEMU boot is single-vCPU and so, I believe,
is `telemetry-test.py`"*. Their resolution corrected it — **`telemetry-test.py` has been `-smp 4`
all along** and was blind only for want of an assertion. The single-core harness was ours. The
harness now runs `-smp 4`, matching theirs.

Two new regression guards, chakshu's peer to agnos's mutation-proven `tlm.cyr` §4d: no row may read
≥ 25% on an idle box, and the aggregate may not either — the unguarded idle park produced ~33% per
phantom row and ~75% aggregate. Plus a third asserting the harness really is multi-core, without
which the other two are vacuous. `tests/agnos_qemu.py` is now **31 checks**.

### Removed — the nameless-row filter, after measuring rather than assuming

v0.10.0 suppressed CPU% for rows with no name, to hide phantom ticks from an AP idle park halting
outside `arch_wait()`. chakshu filed that; **agnos 1.57.1 fixed it**, swept two further halt sites,
and added a mutation-proven multi-core assertion. With the park fixed, the filter only hid real data
and made the busy% numerator under-report whenever a kernel thread does work.

⚠ **The first measurement said "safe to remove" and was wrong** — a single 4-core probe showed every
nameless row at 0%. The very next run showed pid 0 at 61%. That was the hashmap bug above, not a
surviving phantom, but it is a reminder that one sample is not a measurement; the filter had been
masking a chakshu defect as well as an agnos one.

### Fixed — by the toolchain: the AGNOS `k` kill flow was jammed shut, and nobody knew

Not a chakshu edit, but a live user-visible defect this bump repairs, and it would have landed
silently. **Cyrius 6.6.1 rebinds `clock_now_ns` from `sys_uptime_ms()` to `sys_uptime_us()`.**

That matters because of something chakshu already documents about AGNOS elsewhere in this tree:
`uptime_ms` #40 is BSP-only and **frozen while IF is clear**, and a foreground `run` program on
AGNOS executes with IF cleared. So `clock_now_ms()` returned a *constant* for the whole run, and the
kill-confirm dwell in `src/tui.cyr` —

```
if (clock_now_ms() - _tui_confirm_at >= TUI_CONFIRM_DWELL_MS) {   # 250 ms
```

— evaluated `0 >= 250`, always false. `confirmed` could never become 1, so **the `k` kill flow was
permanently jammed shut on the AGNOS TUI** while looking entirely normal: the prompt appeared, `y`
was silently treated as typeahead, nothing died. The same frozen clock meant a transient status
message (`_tui_msg_until = clock_now_ms() + 3000`) never expired and permanently displaced the
key-hint line.

Both are fixed by the rebind — `uptime_us` #95 is rdtsc-based and unaffected by IF.

⚠ **Nothing tested it**, which is why it survived six releases. `tests/agnos_qemu.py` gains a
scenario [5] driving `k` and `kn`, asserting the prompt opens and cancel restores the hint line. It
deliberately does not assert on a process dying — killing agnsh or shu would end the session and
prove nothing about the dwell.

⚠ **The locally installed `~/.cyrius/versions/6.6.0` tree is corrupt** — 7 of its 109 lib files hold
6.6.1's content (`chrono`, `ganita`, `math`, `niyama`, `patra`, `sakshi`, `sankoch`), from the very
non-atomic-install bug 6.6.1 fixes. Nothing shipped wrong: chakshu's committed v0.10.1 lock holds
the true 6.6.0 hashes. But **any "6.6.0 baseline" A/B on this box would silently use 6.6.1 stdlib
bytes** — reinstall 6.6.0 with the fixed `cyriusly` before trusting one. It is also why the two
installed trees show no `chrono` diff while the git tags do.

### Changed — Cyrius `6.6.0` → `6.6.1`, niyama `1.0.7` → `1.0.10`

niyama is the only dep to move; darshana 1.1.1, mihi 1.2.6, ai-hwaccel 2.3.22 and bayan 1.5.5 are
already latest. 6.6.1 folds niyama **1.0.10**, matching the pin — so the tag still names what links
(the fold-vs-pin divergence that bit v0.9.6 has not recurred).


## [0.10.1] — 2026-09-07 — the AGNOS delta line stops saying `n/a`

v0.9.9 audited the syscall alternatives to `/proc/diskstats` and `/proc/net/dev` and **declined both
rates**: the block band's counters had one increment site each and every multi-sector path bypassed
them (so a heavy copy would have rendered a confident `0 B/s`), and the network counters were live
but chakshu's own harness attached no NIC (so they would have read a permanent confident zero).
Both were filed. agnos 1.56.60 fixed the block band and `blk_info` #79's per-tag `lba_bytes`; the
harness now attaches a NIC. So both ship.

```
cpu:  n/a   disk: rd 0 B/s wr 0 B/s   net: rx 0 B/s tx 0 B/s
```

**New `src/snap_agnos.cyr`** renders it through the *same* `_snap_print_rate_bps` the Linux path
uses, so `-p` has one line shape on both targets. Each field is independently a rate or `n/a`, so a
machine with a disk but no NIC still shows its disk rate.

### Added — the aggregate `cpu:` is DERIVED, so the line no longer reads three `n/a`s

The first pass at this cut left `cpu:` as `n/a` on the reasoning that agnos exposes no idle field
and its per-core band is not halt-excluded, so `user/(user+kern)` is "fraction of time in ring 3"
rather than utilisation. Both halves of that are true. The conclusion was wrong.

The two counters are halt-asymmetric **in opposite directions**:

| counter | halt |
|---|---|
| `sysinfo` #35 `+40` band, pooled | **included** — charged unconditionally by privilege of the interrupted context |
| `proclist` #99 `+56` low u32, summed | **excluded** — agnos 1.56.60's guard |

so `busy% = Σ(per-process deltas) / (pooled delta)`. Halted ticks are exactly the residue between
them, and the ratio is real utilisation **without agnos needing an idle field at all**. The
asymmetry was deliberate on their side for one reason — it makes the band a valid denominator for
the per-process column — and it turns out to pay twice.

```
cpu:  0%   disk: rd 0 B/s wr 0 B/s   net: rx 0 B/s tx 0 B/s
```

⚠ **Named processes only in the numerator**, for the same reason the per-process column skips
nameless rows: an AP's idle park is a raw `hlt` outside `arch_wait()`'s guard, so its ticks *are*
charged — to that core's idle kthread. Counting them would report an idle 4-core box as 75% busy.
⚠ A process exiting mid-window drops its ticks from the numerator, so this can under-report on a
churning box. It cannot over-report, which is the direction that matters for a utilisation bar.

### Filed upstream

`agnos/docs/development/issues/2026-09-07-ap-idle-park-bypasses-halt-guard.md`:

1. **`smp.cyr:466-467` is a bare `while (1) { hlt; }`** with its LAPIC timer armed and IF set, so
   every idle tick on APs 1..3 is charged to that core's idle kthread. `arch_wait()` brackets its
   `hlt` with `cpu_in_halt` correctly; this path does not. One line to fix, and invisible in both
   projects' harnesses because each boots a single vCPU — which is why the 1.56.60 gate passed.
2. ⛔ **A request NOT to build something**: no idle field, no halted-tick counter. The derivation
   above already recovers it from the two counters that exist, and a third would carry information
   the first two encode. Worth saying explicitly, because after 1.56.60 it would have been the
   obvious next thing to add.
3. Two doc notes: the ABI doc still says a length-taking `sysinfo` overload is pending upstream when
   `sys_sysinfo_n` shipped in cyrius 6.5.45, and `blk_info`'s `capacity_lbas` remains active-only.

⚠ A code comment in `src/proc_agnos.cyr` claimed the idle-park bug was "Filed." at v0.10.0. It was
not — the issue above is the actual filing, and the comment now names it.

### The guards, which are the whole reason the numbers are trustworthy

- ⛔ **A non-512-byte LBA excludes the total.** The band counts in 512-byte units on every filesystem
  path, but `blk_info` reports the device's real LBA size, which may be 4096 — so the ABI's
  documented `sectors * lba_bytes` recipe is correct *only* at 512 and over-reports 8× otherwise.
  The check is deliberately all-or-nothing: the band totals sectors *across* devices, so one
  4 KiB-LBA device makes the total unconvertible, not just its own share.
- ⛔ **Zero packets in both directions means no NIC, not no traffic.** `net_config` #61 returns a
  legitimate `0` for fields 8-11 when nothing is bound — not `-1` — so every capability probe passes
  and a monitor would render a confident permanent `net: rx 0 B/s` on a machine with no networking.
  A rendered net line is therefore itself proof the counters are live.
- The aggregate `cpu:` **stays `n/a`, and that is not an oversight.** agnos's per-core band is not
  halt-excluded (deliberately — that asymmetry is what makes it a valid denominator for the
  per-process CPU% column), so `user/(user+kern)` is "fraction of time in ring 3", not utilisation.
  There is no idle field to subtract because agnos has no single idle loop to instrument.

### Verified against agnos's own oracle, not by reading a counter once

A rate that always reads 0 is the exact failure v0.9.9 declined to ship, so "it renders" is not
sufficient evidence. `scripts/harness/telemetry-test.py` in the agnos tree boots a real kernel,
generates load, and requires each counter to **increase** — it reports per-process CPU ticks
advanced, network packets *and* bytes advanced on real wire traffic, and per-device disk sectors
counted with out-of-range tags refused. Exit 95, PASS.

`tests/agnos_qemu.py` grows to **27 checks** and its harness gains
`-netdev user,id=n0 -device virtio-net-pci,netdev=n0`. The blanket-`n/a` assertion from v0.9.8 is
replaced by three that require real rates, plus one asserting the old fixed line is *gone*.


## [0.10.0] — 2026-09-07 — Cyrius 6.6.0, and the ecosystem moves together

### Added — CPU% on AGNOS, because agnos fixed the reason it could not ship

v0.9.9 built this column, measured chakshu rendering **itself at 100% while it slept** through its
own sampling window, and backed it out: the tick charge credited `proc_current_get()`
unconditionally, so a process halted in a blocking syscall accrued at wall-clock rate. That was
filed upstream. **agnos 1.56.60 fixed it and credits the measurement by name.**

`cpu_in_halt[cpu]` is now set around the `hlt` in `arch_wait()` and the timer ISR consumes it
read-then-clear before deciding whether to charge. The tick is **dropped, not re-charged** — halted
time belongs to nobody — so the numerator is `utime+stime`, exactly what the shared column head
means on Linux. Measured on a live kernel: chakshu's own row now reads **0%**, not 100%.

- **Numerator** — delta of `proclist_cpu_ticks(rec)`, using the accessor **cyrius 6.6.0 shipped in
  response to chakshu's own filing** (`2026-09-03-agnos-proclist-doc-stale.md`), rather than
  hand-decoding the packed pair.
- **Denominator** — pooled delta of `sysinfo` #35's `+40` band, `(user+kern)` summed over the online
  cores. ⛔ Not wall time: `uptime_ms` #40 is BSP-only and frozen whenever IF is clear.
- ⭐ **And the band is the right denominator *because* it is not halt-excluded.** The per-core
  counters are charged unconditionally, so a halted tick lands in `kern`, which makes the pooled sum
  a true wall-clock tick count. The same asymmetry is why `user/(user+kern)` must never be rendered
  as machine-busy — on an idle box `kern` is mostly halt — so **chakshu still shows no aggregate CPU
  bar on AGNOS**, and `cpu:` stays `n/a`.

Five guards, each because its failure mode is a plausible wrong number rather than an error: no
usable denominator → `n/a` for the whole column; pid unseen at t0 → `n/a`; ticks went **backwards** →
`n/a` (pid is a slot index in a 16-slot table and is recycled, and ticks are zeroed at slot alloc);
percentage clamped to 100; and the AGNOS sampling window raised to **1 s**, because a 100 ms window
against a 100 Hz tick quantises CPU% to 10-point steps — precise-looking noise.

⚠ **Nameless rows render `n/a`, and that is not cosmetic.** The halt exclusion covers `arch_wait()`,
but an AP's idle park is a raw `hlt` outside it with its LAPIC timer armed, so on a multi-core box
every idle tick is charged to that core's idle kthread. Names are set only by the ELF loader, so
kernel threads have none — suppressing CPU% for nameless rows is what stops a wholly idle 4-core
machine rendering three phantom rows at ~33% each. Invisible on the single-vCPU harness, wrong on
iron. Filed upstream.

`tests/agnos_qemu.py` grows to **25 checks**, including the inverted v0.9.9 assertion and a direct
regression guard: chakshu's own row must not read 100%, which is the exact symptom that caused the
backout.

### Changed — Cyrius toolchain pin `6.5.45` → `6.6.0`, and the dep bumps are NOT optional

⛔ **6.6.0 is a breaking minor, and the proof is that the old dep set does not compile under it.**
A control build — 6.6.0 toolchain with v0.9.9's dep tags — fails outright:

```
error:lib/bayan-json.cyr:820:18: a `: stack` enum returns two values — bind both: `var tag, val = f();`
```

Tagged/Result-style returns are now a two-value pair that every call site must bind
(`lib/tagged.cyr:10`, `lib/result.cyr:16`). chakshu's own source needed no change — it binds
nothing of that shape — but bayan 1.5.4 does, so the toolchain and the deps have to move together.
This is recorded because "bump the toolchain, hold the deps" is the usual safe move and here it is
the one thing that cannot work.

Stdlib file list is otherwise **identical** across the span (zero additions, zero removals) and
every module both manifests declare still resolves.

### Changed — dependencies to latest

| dep | 0.9.9 | 0.10.0 | note |
|---|---|---|---|
| darshana | 1.0.0 | **1.1.1** | minor, on a library with a v1.0 API freeze (its ADR 0003) |
| mihi | 1.2.5 | **1.2.6** | |
| ai-hwaccel | 2.3.19 | **2.3.22** | still tracking **mihi's** pin — mihi 1.2.6 pins 2.3.22 |
| niyama | 1.0.7 | 1.0.7 | already latest |
| bayan | 1.5.4 | **1.5.5** | and the tag now names what links (6.6.0 folds 1.5.5) |

The ai-hwaccel move is the tracking rule working, not being suspended: it held at 2.3.19 for two
cuts while mihi pinned that, and moves now only because mihi moved.

### Changed — the lean binary shrank 8.3%, and it was not codegen

**663,704 B → 608,328 B (−55,376).** Decomposed rather than attributed: **ai-hwaccel 2.3.22 marks
its `[deps.bayan]` `optional = true`**, so `bayan-json` leaves the lean closure entirely — the root
lockfile drops from 4 commit-pinned deps to 3 and `lib/bayan-json.cyr` is no longer vendored. The
AGNOS target shrinks by exactly the same 55,376 B, which is what a dropped dependency looks like and
what a codegen change does not.

`shu-ai` moves the other way, +16,440 B (2,925,184 → 2,941,624), where bayan is still declared
directly and is now the larger 1.5.5.

### Changed — `CYRIUS_DCE=1` prunes again, and the release binary is now 399 KB

Since cycc 6.5.16 the DCE'd binary had been **byte-identical** to the plain one — the toolchain
emitted every *declared* stdlib module rather than pruning to what `main` reaches, so `CYRIUS_DCE=1`
was a parity check rather than an optimiser, and README, design-spec §8 and state.md all said so.

**6.6.0 restores pruning.** The lean build measures **608,328 B plain and 399,432 B DCE'd — a 34.3%
cut**. The DCE'd binary is intact: `--version` correct, zero `NEEDED`, and it passes the full smoke
suite (the DCE-parity gate runs `scripts/smoke.sh` against it, which is how this was noticed).

**The gate was widened in the same edit.** Until now `CYRIUS_DCE=1` was byte-identical, so smoke
alone was enough. Now that pruning removes 211 KB from the shipped artifact, `check.sh` and `ci.yml`
both also run `tests/integration_smoke.py` against the DCE'd binary — the only test chakshu owns
that drives the TUI through a real PTY, which is where dropped-but-live code would surface.
Non-vacuity proven: the gate passes on the real binary and fails on a stub. `check.sh` is now
**23 gates**.

⚠ The lean build also gained seven new `undefined function 'bayan_json_v_*'` warnings, all harmless:
they sit in ai-hwaccel's `profile_from_json*` helpers, which `CYRIUS_DCE_VERBOSE=1` lists as dead
and chakshu can never reach. They appeared because ai-hwaccel 2.3.22 stopped pulling the bayan
sublib — the same change that shrank the binary.

⚠ Lean build only — `shu-ai` is unchanged by DCE, so the AI artifact does not move.

That matters because `release.yml` builds with `CYRIUS_DCE=1`, so **the lean artifact users actually
download drops from ~664 KB to ~399 KB** — comfortably inside design-spec §8's revised < 768 KB
target, and within sight of the original 256 KB figure that was set at M0 before chakshu took its
dependencies and has been treated as unreachable since. The three docs that called DCE a no-op are
corrected.


## [0.9.9] — 2026-09-03 — AGNOS stops saying `n/a`

### Added — MEM% on AGNOS is a real number

agnos 1.56.59 answered chakshu's v0.9.8 telemetry filing in full — the issue is archived as
**"✅ RESOLVED — all 9 sections closed"**. `proclist` #99's `+56` slot is no longer reserved: it is
one `store64` of `(rss_pages << 32) | cpu_ticks`, so `load32(rec + 60)` is a live per-process page
count. chakshu renders it as **MEM%**, the first per-process memory figure AGNOS has ever had.

The unit drops straight into the existing shared record — `processes_render`'s
`rss * 400 / mem_total_kb` already expects 4 KiB pages — so the Linux path is untouched.

⚠ **The resolution is 2 MB, not 4 KiB, and that is stated wherever it matters.** The kernel walks
the process page directory and counts PDEs that are present AND user, adding 512 pages per hit, so
the value is always a multiple of 512 — a 22 KB binary reports 6 MB. Each counted PDE is a real 2 MB
physical commitment, so the figure is honest as *"physical memory committed to this process"*; it is
not Linux-comparable RSS and is not labelled as such.

### Not added — CPU% on AGNOS, after building it and measuring it

The tick half of `+56` is live too, and chakshu **implemented the full CPU% column, ran it on a real
kernel, and backed it out.** Recorded because the reason generalises.

The tick charge (`kernel/arch/x86_64/pic.cyr:65-68`) credits `proc_current_get()` with **no halt
exclusion**, and `sleep_ms` #41 halts with the caller still current. So a process blocked in a
syscall accrues ticks at wall-clock rate. Measured under QEMU: chakshu slept for its own 100 ms
sampling window and rendered **itself at 100%, every other process at 0%**.

The quantity is "share of wall-clock ticks while current, *including halted*" — equal to CPU
utilisation only for a process that never blocks. chakshu's column head is shared with the Linux
build, where it means `utime+stime`; rendering this under it would make one name mean two things.
It is the per-process analogue of the missing per-core `idle` field, which agnos declined to guess
at for the same reason. `n/a` stands, with the reason in `src/proc_agnos.cyr`'s header.

### Not added — a disk rate on AGNOS, for a worse reason

The `sysinfo` #35 block band exists and reads cleanly, and it would have been rendered on trust.
An audit of the kernel found `blk_reads_by_tag` / `blk_writes_by_tag` have **exactly one increment
site each**, inside `blk_read_on` / `blk_write_on` — and every multi-sector path bypasses them,
including `ext2_read_block` / `ext2_write_block`. chakshu's own harness builds a 4096-byte-block
ext2 root on NVMe, so both counters stay frozen at their boot-probe value for the whole boot.

Rendering it would have shown a confident `0 B/s` through a heavy copy. `disk:` stays `n/a` and the
finding is filed upstream, along with `blk_info` #79 reporting the active backend's `lba_bytes` for
every tag (an 8× byte-rate error on a secondary device).

### Filed upstream

- `agnos/docs/development/issues/2026-09-03-per-process-ticks-include-halt.md` — the two above,
  plus three measured notes that are not asks (the `net_config` counters **do** work under QEMU, so
  the counting seam agnos chose over chakshu's suggested virtio ring indices was the right call;
  `statfs` on FAT costs 151 ms under `fs_spin_lock` so a capacity panel cannot run per-frame; and
  `f_blocks * f_bsize` is self-declared per volume, so summing volumes double-counts).
- `cyrius/docs/development/issues/2026-09-03-agnos-proclist-doc-stale.md` — `sys_proclist`'s doc
  block still says `+56` is "reserved, always 0 today", which is how chakshu missed the fields for a
  release. Second time a stale upstream note has cost this project a cut.

### Changed — Cyrius toolchain pin `6.5.41` → `6.5.45`

Stdlib file-list diff across the span is **zero additions, zero removals**; every declared module in
both manifests still resolves. The lean binary is byte-identical at 663,704 B. Dependencies are
unchanged — `ai-hwaccel` stays at **2.3.19** because mihi 1.2.5 still pins it, though 2.3.20 exists.

What the bump is actually for: cyrius 6.5.43/6.5.45 carry the AGNOS peers for the telemetry agnos
shipped in 1.56.59 — `mountlist` #104, and `sys_sysinfo_n` for `sysinfo` #35's new tail bands.

⛔ `blkstats` #105 shipped in cyrius 6.5.44 and was **withdrawn in 6.5.45**. agnos minted it, then an
audit found a closed 5-value tag enum over flat arrays is a fixed-size tail block rather than a
syscall, so the counters moved into `sysinfo` #35's tail. chakshu never consumed #105 — it is noted
because the withdrawal is why the pin lands on .45 and not .44.


## [0.9.8] — 2026-09-02 — AGNOS grows a process table

### Added — the AGNOS process table, on `proclist` #99

`shu` on AGNOS rendered the table's column header and **zero rows**. Both `roadmap.md` and
`state.md` recorded that as blocked upstream, "no chakshu-side workaround", and it was cited as one
of the reasons the v1.0 milestone premise does not hold.

**It had not been true for some time.** agnos 1.56.47 minted `#99 proclist`, and the cyrius wrapper
has shipped since **6.5.35** — the pin chakshu had *before* the v0.9.6 bump. The blocker outlived
its own fix because nothing re-read the syscall table. (Same failure as v0.9.7's "sandhi dlopens
libc": a stale claim repeated from the repo's own docs.)

- **New `src/proc_agnos.cyr`** fills chakshu's shared 56-byte record from proclist's 64-byte
  snapshot, so `processes_render` and the TUI need no AGNOS branch. `processes_sample1` /
  `_delta` / `_sample2` each dispatch to it under `#ifdef CYRIUS_TARGET_AGNOS`; **no call site
  changed** and the Linux path is untouched.
- **Verified on a real kernel**: `tests/agnos_qemu.py` now asserts the table is populated, that
  pid 1 is present, that no row reports a fabricated `0`, and that USER reads `root`. The suite goes
  **17 → 21 checks** and renders pid 0–3 under QEMU (agnos 1.56.58).

**CPU% and MEM% read `n/a`, not `0`.** The kernel does not track per-process cpu time or rss (the
ABI reserves `+56` for them). A row claiming `0%` for a spinning process would be data the monitor
invented; `n/a` is a fact about the kernel — the rule `src/tui.cyr` already argues for and did not
previously apply to its own primary panel.

**USER reads `root`, and that is not the same kind of answer.** proclist carries no uid field, so
the first cut rendered `n/a` there too. That was wrong: `getuid` #15 is the literal `return 0`
(`kernel/core/syscall.cyr:8657`) and no per-task uid exists anywhere in the agnos kernel — it is
single-user, so every process genuinely **is** root. `n/a` would have been feigning ignorance we do
not have. Caught by auditing the kernel source before filing an upstream issue about the "missing"
uid; the issue now explicitly asks agnos **not** to add one.

⚠ **That fix then hung the AGNOS boot, and `tests/agnos_qemu.py` caught it.** Setting uid to 0 made
the render call `users_name_for(0)` → `users_load()`, which allocates a 64 KB buffer and opens
`/etc/passwd` — a file agnos does not have, on a platform with no procfs. The `uid == 0` → `root`
short-circuit now sits **before** `users_load()`, so that path is never entered. The ordering is
load-bearing, not a micro-optimisation, and is commented as such. On Linux the answer is identical
to what the passwd scan returns.

**`ready` and `running` both render `R`.** Linux's `R` covers `TASK_RUNNING`, which is *both*
on-CPU and on-runqueue, so this matches the semantics a reader already knows rather than losing
fidelity. `claiming` has no Linux counterpart and renders `C`.

**`--sort cpu|mem` falls back to PID on AGNOS.** Both rank on the same sentinel, so every row would
compare equal and the result would be arbitrary kernel-slot order wearing a sort's name. `--sort
name` is genuine (proclist carries it) and `--sort user` needs no special case — every row is root
and that comparator already tiebreaks on pid, so it degenerates correctly on its own.

**An unnamed slot renders `[n/a]`, not `[]`.** pid 0 (the idle task) is never named by the ELF
loader, and an empty `[]` reads as a truncation bug rather than as an absent name.

### Known gaps, filed upstream

`docs/development/issues/` in the agnos repo — see that filing for the audited list. In summary:
volume capacity is **not** missing (`statfs` #103, `blk_enum` #75, `blk_info` #79 all exist); what
is absent is per-device disk and per-interface network **I/O counters**, per-process cpu/rss/uid,
and load average. Separately, `kernel/core/syscall.cyr:10213` `kprintln`s
`proclist: first call from ring 3` to the console on first call, which lands in the middle of
`shu -p` output — a mode design-spec §2.2 calls "sacred for pipes".


## [0.9.7] — 2026-09-02 — the no-libc rule loses its exception, and `shu-ai` builds for AGNOS

### Fixed — `shu-ai` no longer links a libc bridge, and the "documented exception" was obsolete

For five releases this repo asserted, in `CLAUDE.md`, `README.md`, `docs/development/state.md` and
`docs/development/roadmap.md`, that:

> `shu-ai` pulls sandhi, whose HTTP/TLS client dlopens libc (`getaddrinfo`/libssl), so the AI build
> is *not* a pure no-libc binary and its live path only runs on a libc host.

**That was stale, and it was load-bearing** — `roadmap.md` cited it as one of three reasons the v1.0
milestone premise ("ship as the AGNOS default AI-augmented monitor") did not hold, in the form
*"`shu-ai` cannot run at all — sandhi dlopens libc, which AGNOS has no host for."*

What was actually true: **cyrius 6.1.21 inverted the TLS default.** The sovereign native stack
(`lib/tls_native*.cyr` — a full TLS 1.2/1.3 implementation, ~310 KB of Cyrius source with a
sigil-backed X.509 chain) became the no-flag default backend, and libssl became the deprecated
opt-out. sandhi has also had an IPv4-literal fast path and its own UDP DNS resolver for just as
long, so `getaddrinfo` was never on the default path either.

chakshu was still linking the libssl half for one mechanical reason: `lib/tls.cyr` compiles **both**
transports in, and every preprocessor guard in it is `CYRIUS_TLS_LIBSSL`-only — there is no upstream
flag that compiles the libssl bridge *out*. So chakshu removes it from below.

- **New `src/nolibc.cyr`** — four definitions that take the place of `lib/fdlopen.cyr` in the
  closure. `tls.cyr:218` gates the entire libssl path on `fdlopen_helper_available()`; returning 0
  makes `_tls_init()` bail before `fdlopen_init_full`, before both `dlopen`s and before every
  `dlsym`. The other three are defined only so the compiler can resolve the call sites, and each
  returns the failure value its caller already checks.
- **`ai/cyrius.cyml` no longer declares `fdlopen` or `dynlib`** — the two FFI on-ramps. `dynlib`
  turned out to be reachable *only* through the fdlopen path, so it left with it. `random` was
  added: the native handshake needs entropy, which `lib/random.cyr` takes from `getrandom(2)`.

**Result — `shu-ai` is now pure-syscall.** `dlopen`, `dlsym`, `getaddrinfo`, `ld-linux-x86-64.so.2`
and the `dlopen-helper` path are all **gone from the binary**. Both binaries are statically linked
with zero `NEEDED` entries and no program interpreter. The no-libc rule now has **no exception**.

⚠ Stated honestly: `libssl.so.3` and `libcrypto.so.3` survive as two dead `.rodata` strings from
`tls.cyr`'s unreachable branch, because of the missing upstream guard above. No code path can reach
them — the machinery that would use them is not linked — but they are visible to `strings`, and the
gate below deliberately does **not** assert their absence rather than assert something false.

### Verified — the native TLS stack really does the handshake

Not inferred. A raw TCP listener captured the first bytes `shu-ai` sends to an `https://` gateway:

```
16 03 03 00 9d 01 00 00 99 03 03 …  0006 1302 1303 1301 …
^^ record 0x16 = handshake     ^^ 0x01 = ClientHello
                                     cipher suites: TLS_AES_256_GCM_SHA384,
                                     TLS_CHACHA20_POLY1305_SHA256, TLS_AES_128_GCM_SHA256
```

…with the `supported_versions` (`0x002b`) extension present, i.e. a genuine **TLS 1.3** ClientHello
from a binary that links no libc. Against a self-signed local server both the old (libssl) and new
(native) builds behave identically — connection refused at certificate verification — so this is not
a functional regression, and `tests/hoosh_stub_smoke.py` still passes end-to-end.

### Added — `shu-ai` now compiles for AGNOS

`cyrius build --agnos main.cyr` produces a **2,880,824 B** AGNOS ELF. This could not previously be
attempted at all. Three real portability bugs surfaced once the libc blocker was gone, all in
`_ai_log_open` (the `--with-logs` path validator): `O_NONBLOCK` and `SYS_FSTAT` do not exist on
AGNOS, and `sys_readlink` takes four arguments there rather than three.

The fix is **fail-closed**, not a workaround. That validator's whole design is: open with
`O_NOFOLLOW`, `fstat` *that fd*, then canonicalise via `/proc/self/fd/<fd>` and apply the denylist to
the resolved path — which is what closed audit finding F1 (`CHAKSHU_LOG_PATH=/proc/self/environ` put
the entire process environment into the AI prompt). **AGNOS has no procfs, so step 3 is not
implementable there.** Reading the file anyway would reintroduce F1 on the one target that cannot
check for it, so `--with-logs` fails closed on AGNOS: the open is refused, the user is told why in
AGNOS-specific wording (the Linux message names reasons that cannot apply there), and the log block
is omitted from the prompt. `--explain` and the `?` overlay work normally.

### Added — two gates, in `scripts/check.sh` and `.github/workflows/ci.yml` in the same edit

- **no-libc posture** — both binaries must be statically linked with 0 `NEEDED` and no interpreter;
  neither may contain `dlopen` / `dlsym` / `getaddrinfo` / `ld-linux-x86-64.so.2` / `dlopen-helper`;
  `ai/cyrius.cyml` may not re-declare `dynlib`/`fdlopen`/`cffi`/`pam`; and `src/nolibc.cyr` must
  still define the refusal.
- **`shu-ai` AGNOS build** — the target the whole change was for.

Both proven non-vacuous: re-declaring `fdlopen` in the manifest fires it, renaming the refusal in
`src/nolibc.cyr` fires it, and dropping a dynamically-linked `/bin/ls` in as `build/shu` fires it on
`NEEDED` *and* on `ld-linux`. `check.sh` is now **22** gates.

⛔ **The no-libc gate shipped broken and red-ed CI on its first run — recorded because the failure
mode is instructive.** It was written as two inline copies, one in `ci.yml` and one in `check.sh`.
GitHub Actions runs `run:` blocks under `bash -e`; `check.sh` runs under `set -u` with no `-e`. And
**`grep -c` exits 1 when the count is zero**, so:

```sh
n=$(readelf -d "$b" | grep -c NEEDED)   # 0 matches -> rc=1 -> -e kills the step
```

killed the CI step on a *correctly static* binary. The gate failed **precisely because the tree was
clean**, and died before printing a single diagnostic — the CI log showed `exit code 1` and nothing
else. It was green locally, because `check.sh` has no `-e`.

Fixed twice over: every count now takes `|| true`, and the gate moved into **`scripts/nolibc-check.sh`**,
invoked identically by both callers — the arrangement `scripts/toolchain-pin-check.sh` already uses,
so the two cannot diverge in logic *or* in shell flags again. It also gained a vacuity floor (both
binaries must actually have been examined). Now verified to exit 0 on a clean tree under `sh`,
`bash -e`, `bash -eu` and `bash -euo pipefail`, and to exit 1 on all four breach probes under
`bash -e`. The lesson generalises: proving a gate FAILS on bad input is not enough — it must also be
proven to PASS under the caller's real shell semantics.

### Changed — the v1.0 blocker list is one item shorter

`roadmap.md`'s decision block listed three reasons the AGNOS premise fails. One of them —
*"`shu-ai` cannot run at all"* — is now false and has been struck. The other two stand and are
genuinely upstream: AGNOS still exposes no procfs and no process-enumeration syscall, so the process
table is empty and load/cpu/disk/net render `n/a`. The release matrix still ships no AGNOS artifact.

### Binary size

| binary | 0.9.6 | 0.9.7 | Δ |
|---|---|---|---|
| lean `shu` | 663,704 B | 663,704 B | 0 — untouched |
| `shu-ai` | 2,960,696 B | **2,925,168 B** | −35,528 (−1.2 %) |
| `shu-ai-agnos` | *(could not build)* | **2,880,824 B** | new |

The AI build got *smaller* by removing the libc bridge.

## [0.9.6] — 2026-09-02 — toolchain + dependency refresh, and the manifests stop being a ledger

### Changed — Cyrius toolchain pin `6.5.35` → `6.5.41` (both manifests)

The stdlib file-list diff across the span is **one addition, zero removals** (`hashseed.cyr`, new
per-process hash seeding). All 22 lean and 37 AI declared stdlib modules still resolve by name —
no repeat of the `json`→`bayan` or `agnosys`→`sys` class of break. Top-level symbol count
10,908 → 10,973 (65 added, **0 removed**).

Three folded-in libraries move with the toolchain:

- **sandhi 1.9.14 → 1.9.15.** The only functional change is an SSE fix: the parser no longer
  consumes a line belonging to an event still being assembled, which previously caused **silent
  event loss** whenever a TCP read boundary split a field line from its terminating blank line —
  "no error, no short read, no truncation the caller could detect". That is exactly the path
  `shu-ai`'s streamed `?` overlay runs on, so this is a live bugfix chakshu inherits for free.
  All 8 `sandhi_*` entry points `src/ai.cyr` calls are unchanged in name and arity (public fn
  surface 842 → 842, zero removals).
- **bayan 1.5.2 → 1.5.4** — see below; additive only (944 → 996 symbols, all 52 additions in the
  `bayan_toml_*` family, **zero removals, zero signature changes**).
- **niyama** unchanged at 1.0.7; the folded copy is byte-identical to the git-dep dist.

`hashmap` hashing became per-process randomized. Structurally harmless here: chakshu only ever
makes key-addressed `map_u64_*` calls and never iterates a map, so no output ordering depends on it.

### Changed — `[deps.bayan]` `1.5.2` → `1.5.4`, because the pin had stopped describing the build

**Cyrius 6.5.39 reversed the precedence between a git dep and a same-named stdlib leaf** (bisected:
6.5.38 silently lets the dep artifact overwrite the stdlib snapshot; 6.5.39 keeps the stdlib
snapshot, skips the dep artifact, and warns). Crossing that boundary made `ai/cyrius.cyml`'s
`tag = "1.5.2"` inert — `cyrius deps` kept the toolchain's folded bayan **1.5.4** and skipped the
pinned 1.5.2 dist, so the manifest asserted one version while a genuinely different file linked.

Moving the tag to 1.5.4 does not change a single byte of the binary — 1.5.4 was already what
compiled. It makes the declaration true: the skipped artifact is now **byte-identical** to the
kept stdlib copy (`md5 21e1dc32…` for all three of `ai/lib/bayan.cyr`, the 6.5.41 stdlib copy, and
the 1.5.4 dep dist). The block itself stays — deleting it would let ai-hwaccel's transitive
`dist/bayan-json.cyr` sublib land beside the monolith and produce 163 duplicate symbol definitions.

### Changed — both `cyrius.cyml` manifests cut from 328 lines to 130

The manifests had accreted ~200 lines of per-bump archaeology, and a material fraction of it was
**already false**: it described mihi 1.2.4 / ai-hwaccel 2.3.18 while the pins read 1.2.5 / 2.3.19,
and it documented stdlib entries (`bayan`, `unicode`, `agnosys`, `net`, `sandhi`, `niyama`) that
were not in the lean array at all. A manifest is for compilation; history belongs in the changelog
and `docs/development/state.md`, where it is indexed and read.

Root 230 → 67 lines, `ai/` 98 → 63. **Every functional line is preserved character-for-character** —
a comment-stripped diff of old vs new shows the pin as the sole difference in each file, and the
lean binary built from the minimal manifest is `sha256 9e08aa45…`, byte-identical to one built from
the verbose manifest at the same pin. What survives is one short line of intent per block, keeping
the four load-bearing invariants that a future editor could otherwise break: no transport modules
in the lean manifest, sandhi as a stdlib module and never a git dep, niyama never consumed both
ways at once, and the ai-hwaccel pin tracking **mihi's** tag rather than ai-hwaccel's latest.

⚠ One trap worth recording: the CI lean-network gate greps the range from `[deps]` to the next `[`
line, which **includes the comments in that window**. A one-line survivor quoting `"sandhi"` or
`"niyama"` there would turn CI red. Verified non-vacuously — injecting exactly that comment fails
the gate.

### Dependencies held, deliberately

| dep | pin | latest | why |
|---|---|---|---|
| darshana | 1.0.0 | 1.0.0 | current |
| mihi | 1.2.5 | 1.2.5 | current |
| niyama | 1.0.7 | 1.0.7 | current |
| **ai-hwaccel** | **2.3.19** | **2.3.20** | **held.** The pin tracks mihi's own `[deps.ai-hwaccel]` tag, and mihi 1.2.5 pins 2.3.19 |

This cycle is exactly the case the tracking rule exists for — ai-hwaccel's latest and mihi's pin
have diverged, so "update everything to latest" would have been the wrong move. (2.3.20 is in any
case not a body change: its `dist/ai-hwaccel.cyr` differs from 2.3.19's only in the version header,
and the two `dist/*.deps` sidecars are identical.)

### Fixed — `scripts/check.sh` had drifted from `ci.yml` for the third time

The whole point of `check.sh` is that it *is* the CI gate rather than resembling it. An audit of the
two files side by side found it had silently fallen behind again, in four ways — each proven with a
probe that turns CI red while `check.sh` stayed green:

- the **entire DCE-parity step** was missing (`CYRIUS_DCE=1` build + smoke on the DCE'd binary);
- three of CI's eight security assertions were absent — the **FFI/dynlib/pam import scan**, the
  **large-buffer awk**, and the **non-`CHAKSHU_` env-var read scan** (probes: adding
  `include "lib/dynlib.cyr"`, `var _probe_big[9000];`, and `getenv("HOOSH_API_KEY")` each failed CI
  and passed `check.sh`);
- `AI_SRC` was a hardcoded three-file list where CI globs `ai/*.cyr`, and CI's "the gate is dead
  again" empty-guard was missing;
- the required-files list checked 8 files against CI's 11 (`CONTRIBUTING.md`, `cyrius.cyml`,
  `docs/adr/0001-binary-name-shu.md` absent).

All four are closed. `check.sh` now runs 20 gates.

### Binary size

Measured clean-room on both toolchains (isolated `CYRIUS_HOME` for the baseline — the wrapper
re-execs to the manifest pin but resolves `cycc` from `~/.cyrius/bin`, so a bare pin edit silently
compiles with the *current* cycc):

| binary | 6.5.35 | 6.5.41 | Δ |
|---|---|---|---|
| lean `shu` | 659,592 B | **663,704 B** | +4,112 (+0.62 %) |
| `shu-agnos` | 657,320 B | **657,368 B** | +48 (+0.007 %) |
| `shu-ai` | 2,936,056 B | **2,960,696 B** | +24,640 (+0.84 %) |

No codegen swing of the 6.5.16 class. Lean `shu` holds against design-spec §8's revised
< 768 KB target with ~120 KB of headroom.

### Benchmarks re-captured — and the CPU rise is *not* this cut

`docs/benchmarks.md` promises every figure is measured rather than carried forward, so the whole
file was re-taken on 6.5.41. The 1 Hz TUI CPU reads **0.600 %** against v0.9.5's 0.533 % — a rise,
on a release that changed no monitor source.

Rather than assume, a **same-box 6.5.35 control** was rebuilt from this tree with an isolated
`CYRIUS_HOME` (the wrapper re-execs to the manifest pin but resolves `cycc` from `~/.cyrius/bin`,
so editing the pin alone compares a toolchain against itself) and benchmarked in alternating runs:

| | 1 Hz | 4 Hz | peak RSS |
|---|---|---|---|
| cyrius 6.5.35 control | 0.633 % / 0.600 % | 2.283 % | 4,692 kB |
| cyrius 6.5.41 this cut | 0.650 % / 0.600 % | 2.332 % | 4,712 kB |

The toolchain delta (≈ +0.02 pp) is **smaller than one binary's run-to-run spread** (±0.05 pp). The
gap against v0.9.5 is box state — kernel 7.1.9-arch1-2 → 7.1.10-arch1-1, and a process count that
drifted 283 → 293 during the run itself. Which is the §8 complaint restated: a CPU budget with no
named workload cannot separate a regression from a busier machine, and this cut demonstrates the
unstated workload moving the reading further than a whole toolchain generation does.

Still recorded as a **miss against `< 0.5 %`**, not waived. Other figures: peak RSS 4,712 kB
(vs < 8 MB), cold start 0.343 ms (vs < 5 ms), `shu -p` 109.4 ms wall = 100 ms sample window +
~9.4 ms work (vs < 30 ms of work).

### Verification

`bash scripts/check.sh` — **20 passed, 0 failed**. 179 monitor + 39 AI unit tests, 29 smoke gates,
14/14 PTY scenarios. `tests/agnos_qemu.py` passes **17/17** against the 6.5.41 `--agnos` binary
(booted on a real AGNOS kernel under QEMU — not part of CI).

Not run: the manual TUI check against a **live** hoosh. The folded sandhi 1.9.15 SSE fix touches the
streamed `?` overlay and nothing automated exercises a live stream (`hoosh_stub_smoke.py` covers the
`--explain` one-shot only), so that is the one behaviour in this bump a gate cannot vouch for.


## [0.9.5] — 2026-08-25 — the six §1 features that were in scope since M0

### Added — `scripts/check.sh`: run locally exactly what CI runs

⛔ **This release and the last each shipped a red build**, both from the same mistake: a hand-rolled
local sweep that *resembled* the CI gate instead of *being* it. v0.9.4 missed the AI-privacy scan
because it lives in a separate CI job and was never run locally; v0.9.5 missed an fmt drift because
the local loop walked `src/` and `ai/` while the gate also covers `tests/*.tcyr` and
`ai/tests/*.tcyr`.

`scripts/check.sh` runs all 18 gates in CI's order, including the two jobs that are easy to forget
because they are not the build job. Every gate was mutation-verified: reintroducing the exact fmt
drift CI caught, deleting a denylist entry, and declaring a network module in the lean manifest each
turn it red.

`CLAUDE.md`'s work loop now names it as step 3, with the rule that a gate added to `ci.yml` is added
here in the same edit — a local runner that silently lags CI is worse than none, because it
manufactures false confidence.


### Added — per-core CPU, per-device disk, per-interface network, and a USER column

design-spec §1 listed all four as in scope from M0. None was implemented and none was ever formally
descoped; v0.9.4 recorded the gap, and this release closes it. Together with swap/cached/buffers in
v0.9.4 that is **all six**.

Per-core meters, a swap meter and a USER column are htop's *default screen* — a monitor whose stated
goal is replacing htop could not omit them. The aggregate actively hides what a reader is usually
looking for: one pegged core on an otherwise idle 16-core box reads as 6 %.

`-p` gains `core:`, `disk:` and `net:` breakdown lines. The TUI appends per-core to its existing
cpu row **only when the terminal is wide enough** — a new row would cost a process row on every
terminal, and the process table is what the monitor is for.

### Fixed — the aggregate disk rate double-counted every partition

Found by building the per-device view, which printed `sda` and `sda2` side by side with the same
6 MiB/s while the summary said 12. A partition repeats its parent disk's sectors, and the aggregate
summed both. `proc.cyr` had carried *"a precise filter using sysfs lives at M2"* since M1.

⚠ The first fix **probed `/sys/block` and was wrong** — it is the precise test, but it made
`proc_diskstats_agg`, a pure parser the unit suite feeds synthetic fixtures, depend on the *host's*
device set: the "mdctl is included" assertion started failing because this box has no
`/sys/block/mdctl`. A parser whose result depends on the machine running the test cannot be tested.
It is now a pure string test — parent + optional `p` + digits — and the aggregate is implemented on
top of the per-device walk, so the summary and the breakdown cannot disagree.

### Changed — the USER column is resolved lazily, because it was not free

Reading `/proc/<pid>/status` for every pid took the TUI from **0.500 % to 0.866 %** of a core at
1 Hz — a 73 % rise. It is now read for every pid only when `--sort user` is in effect (a sort key
must be known for every row); every other sort leaves a sentinel and resolves the displayed rows
lazily, the same trick already used for cmdline. That brought it back to 0.517 %.

uid → name comes from `/etc/passwd` parsed once and cached (`src/users.cyr`). No `getpwuid`: that is
libc, and the lean `shu` links none. An unresolvable uid renders as its **number** — a container
with no `/etc/passwd` is normal, and a number is real information where a blank column is not.

⚠ **`-p` output shape changed**: the table header is now `   PID USER      S  CPU%  MEM% CMD`.
Scripts matching the old header need updating. `scripts/smoke.sh` gates the full header rather than a
prefix, so dropping the column again would be caught.

### Added — `docs/cli-contract.md`, the v1.0 surface (criterion 1)

chakshu ships a binary, so "public API frozen" means the **command surface**. States every flag's
argument shape, the exit-code matrix, `-p`'s line contract, the key bindings, and the semver rule for
what forces a v2 — plus, explicitly, what does *not* freeze.

⛔ It ends with **7 open questions that must be settled before a 1.0 tag**, because each becomes a
breaking change afterwards: `--watch`'s optional argument, no `--` end-of-options, no `--flag=value`,
`-p` colliding with both incumbents, `--top` reading as a mode, `--explain` exiting 0 on an
unreachable gateway, and inconsistent mode-incompatible-flag handling.

### Changed — v1.0 criterion 4 substituted, with the reason recorded

"≥1 downstream consumer green" is meaningless for a binary with no library surface — nothing can
import chakshu. The AGNOS ISO was rejected as circular (chakshu is not on it yet) and "the smoke
suite" as self-referential. The substitute is the property the criterion exists to check — that the
frozen surface is exercised by something other than its own unit tests. Reversible if chakshu ever
grows a library surface.

### ⚠ design-spec §8's 1 Hz CPU budget is now MISSED, and is recorded as a miss

**0.533 % against `< 0.5 %`.** It was 0.500 % at v0.9.4 — at the budget rather than within it — and
this release's parsing added ~0.033 %. Not waived and not adjusted to fit: §8 is a v1.0 contract and
this is the number. The target is also not checkable as written, since it states no process count
while the cost is linear in it. See [`docs/benchmarks.md`](docs/benchmarks.md).

### Tests

179 monitor unit tests (was 153) — the new parsers are fixture-tested rather than only exercised
against this host. `scripts/smoke.sh` gained six gates, each asserting one v0.9.5 line so a
regression names itself, plus one proving the USER column resolves `pid 1` to `root`. All six were
mutation-checked: removing the line each guards makes it fail.


## [0.9.4] — 2026-08-25 — v1.0 readiness: security audit, fractional `--rate`, and the docs told the truth again

### Changed — the AI-privacy CI gate now checks for a REFUSAL, not for silence

The gate failed the audit fix that closed A1. It grepped the AI sources for a quoted
home-directory literal and failed on any hit — correct for most of this file's life, when any
mention meant the prompt path could read a home directory. A denylist inverts that: the literal has
to be present precisely so the path can be refused.

Rewritten rather than relaxed. A line may carry the literal only if it is marked `# privacy: DENY`
**and** is structurally a refusal (`return 0;` on the same line), so the marker cannot wave through a
line that actually reads. CI now also asserts all four denials (`/proc/`, `/sys/`, `/dev/`, `/home/`)
still **exist** — deleting one fails, which the old rule could never catch: it could only see a read
being added, never a refusal being removed. Mutation-verified in both directions.

### Fixed — lint: three untracked deferrals, two over-long lines, doubled blank lines

One of the deferrals was a stale claim rather than a deferral: `src/tui.cyr` still said "auto and
always behave identically in TUI mode for now" — false since v0.9.2 and contradicted by the note
directly beneath it. Removed rather than annotated; a stale claim sitting beside its own correction
is worse than no comment. The other two are real deferrals (focus-panel depth; promoting
reverse-video into darshana) and are now cross-referenced to `roadmap.md` "Post-v1", where they have
been recorded so the reference points at something.

### Security — audit PASS, 14 confirmed findings fixed

Full report: [`docs/audit/2026-08-25-audit.md`](docs/audit/2026-08-25-audit.md). Four surfaces that
shipped after the v0.7.13 sweep and had never been audited. 38 findings raised, **14 confirmed**, 24
refuted by an independent adversarial pass. GPU telemetry came back clean.

Two HIGH findings are worth stating in full:

- **`--watch` silently dropped security events.** Partial records were carried in a 512-byte buffer
  against a 4096-byte read window, so a record straddling a read boundary was not truncated — it was
  **erased**. No counter, no stderr, exit 0. **Measured: 71 of 300 records lost (23.7%)** on a
  realistic mixed-size stream. The CHANGELOG asserted the opposite ("Partial records are carried, not
  dropped") and has been corrected. Silence in a security monitor reads as "nothing happened", which
  is a lie in the quiet direction. Carry raised to 4096 B; records too long for any window are now
  skipped **and counted**, with the count shown in both the dump and the panel.
- **`$CHAKSHU_LOG_PATH` put the process environment on the wire.** `CHAKSHU_LOG_PATH=/proc/self/environ`
  folded every environment variable into the prompt sent to hoosh — a direct breach of CLAUDE.md's
  binding rule. A first fix using a string-prefix denylist was **itself insufficient**: a symlink, a
  doubled slash and a relative path each defeated it. ⚠ A type check does not help either —
  `/proc/self/environ` reports `S_IFREG`. Now: `O_NOFOLLOW` open, `fstat` on that fd (closing the
  TOCTOU window too), resolve via `/proc/self/fd/<n>`, denylist the canonical answer.

Also fixed: `rename()` log rotation froze the stream forever while the panel reported healthy;
`watch_open` blocked forever on a FIFO; the redaction vocabulary knew only `eyJ`/`AKIA`/`ASIA` so
every modern provider token (`ghp_`, `xoxb-`, `sk_live_`, `glpat-`, …) walked through; only the first
`=` in a token was examined, so `Server=db1;Password=…` leaked; UTF-8 clipped mid-codepoint; the
AGNOS `0xE0` prefix was lost at drain boundaries, so **a media key could quit the TUI**; `_ag_shift`
latched with no resync, making the AGNOS TUI **unquittable** after one lost break byte; and
`_ag_drain` trusted the kernel's returned count with no upper clamp, decoding stack residue into
keystrokes.

### Added — `--rate` accepts fractional Hz (0.2–10), as design-spec §7 always promised

The spec promised `0.2–10` for nine releases while the binary refused anything below 1, on the stated
grounds that fractional Hz "needs atof". No float is required: a rate is a decimal with at most three
fraction digits, so it parses as integer **millihertz** with exact arithmetic to the millisecond.

⚠ This is not cosmetic. htop's default refresh is 1.5 s and btop's is 2000 ms; integer Hz could
express **neither**, so a monitor whose stated goal is replacing them could not be set to either
one's default. Now `--rate 0.5` = 2 s and `--rate 0.667` ≈ 1.5 s. Parser split into `src/rate.cyr`
so it is unit-testable — `tests/chakshu.tcyr` gained 23 assertions covering both accepted and
malformed input, because `atoi` silently returns 0 for `"abc"`, `""`, `"."` and `"-1"` alike.

### Added — swap, cached and buffers (design-spec §1, in scope since M0, never implemented)

`-p` gains a `buff / cache` line and a `swap:` line; the TUI folds all three onto the existing memory
row so the process table loses no space. A machine with no swap reports `none configured` rather than
`0 MiB / 0 MiB`, which reads like a failed probe.

⚠ Cached matters more than it looks: Linux page cache is reclaimable, so "used" alone overstates
pressure badly — a box at 55 GiB used with 50 GiB cached is not under memory pressure at all.

### Added — `tests/literal_len_check.py`, the gate the P-1 sweep specified and nobody built

Cyrius's write path is `syscall(1, fd, "text", N)` with `N` typed by a human and unchecked by the
compiler: too small truncates, too large reads past the literal into `.rodata`. The build is green
either way. `src/cli.cyr` says the class "has already bitten us twice"; the sweep found five more and
named this gate its highest-value item. It found three still shipping on its first run — including a
65-byte error declared as 62, cutting the stream-unavailable message off mid-word in the exact path a
user hits when their event log is missing. Wired into CI.

### Added — an AGNOS compile gate in CI, and `--explain` now validates its command line

The `--agnos` build was the **only unguarded build in the project**, and it is the one the v1.0
milestone is named after. Nothing under `.github/workflows/` had ever invoked it, so every Linux gate
could stay green while the AGNOS binary failed to compile — and it has: the v0.7.13 `SYS_IOCTL`
addition broke it outright and nothing noticed until v0.9.3 went looking.

Separately, `--explain` returned from inside the argument loop, so it was the one path that never
validated the rest of the command line: `shu-ai --explain 1 --bogusflag` ran the AI call and exited 0
while every other mode rejected the flag. Freezing a CLI that validates everywhere except one path is
a defect, not a quirk.

### Added — `docs/benchmarks.md` and `docs/audit/`, closing two v1.0 criteria

Benchmarks captured with a stated method and a committed harness (`tests/bench_tui.py`), including
what is deliberately **not** benchmarked. Two §8 rows turned out not to be checkable as written: the
1 Hz CPU budget is met only by rounding (**0.500%** against `< 0.5%`) and has no stated process
count, and "first TUI frame < 50 ms" has no work-vs-wall definition.

### Fixed — documentation that was wrong, not merely stale

`README.md` was six releases behind and wrong in ways that would mislead a first user: wrong version,
wrong binary sizes, `shu-ai --watch` when `--watch` is deliberately in the **lean** build so it works
on a no-libc AGNOS box, and a key table claiming `Esc` quits — it clears the filter. `state.md`
contradicted itself, the roadmap and the manifest in six places. `design-spec.md` §7 omitted three
flags, misstated `--rate`, and still called `--with-logs` "pending"; §9 promised a double-fault
termios recovery path that does not exist; §12 listed GPU monitoring as deferred after it shipped.

⛔ §1 now annotates the **six features listed as in scope that were never implemented and never
descoped** — per-core CPU, swap, cached/buffers, per-device disk, per-interface network, and
sort-by-user. Two of the six ship in this release.

### Added — a v1.0 criteria checklist in the roadmap

chakshu had none. `first-party-documentation.md` requires every repo to publish its own, and the
absence is exactly why the gaps above were invisible from inside the repo: the 1.0.0 section tracked
five *distribution* acts and not one quality gate.

⛔ The roadmap also now records that **the 1.0.0 milestone's premise does not currently hold** — see
that file for the decision.


## [0.9.3] — 2026-08-24 — AGNOS parity: the TUI runs there now

The roadmap recorded `shu -p` as "the working AGNOS path". It was not. On a real
AGNOS boot `shu -p` printed three lines and died:

```
host: agnos  up: 0d 00:00  load: chakshu: cannot read /proc/loadavg
run: exit 1
```

Fixing that surfaced a second failure — `run: exit 142` — that turned out not to be
a chakshu bug at all. Both are closed here.

### Requires AGNOS with the ring-3 stack fix

`exit 142` is AGNOS's `128 + 14` — a page-fault kill. Both of the kernel's ELF
loaders map a full 2 MB page for the user stack, then set the entry `rsp` near the
**bottom** of it (`stack_base + 0x3000` / `+ 0x4000`), so a program got 12–16 KB of
downward growth while ~2.03 MB of the same mapped page sat unused above `rsp`.
chakshu's `-p` snapshot nests an 8 KB buffer inside another 8 KB frame, ran off the
bottom into the guard page, and was killed with no other diagnostic.

Measured on AGNOS before the fix: a probe with a 8 KB single-frame local returns;
16 KB is `exit 142`. After: 16 KB, 64 KB, 256 KB and 1 MB all return.

The fix is upstream in `agnos kernel/core/elf.cyr` (cycle 1.56.46) — the SysV init
block moves to the top of the page, giving 0x1FF000 (2,093,056 B) of stack with
argv/envp capacity byte-identical. **chakshu 0.9.3 on AGNOS requires that kernel.**
Nothing changed on the Linux side; this was never reachable there.

### Added — an AGNOS-native TUI input path (`src/tui_agnos.cyr`)

The Linux TUI stands on three things AGNOS does not have: termios raw mode,
SIGWINCH, and epoll with a per-fd data tag. darshana's AGNOS `tty_raw` returns -1
*by design*, and chakshu's bail on that return sat **before** the render loop — so
the TUI was unreachable on AGNOS rather than merely degraded.

AGNOS offers a different shape, and it maps cleanly onto a poll loop:

| Linux | AGNOS |
|---|---|
| termios raw + `read(0)` byte stream | `kbscan` #42 — non-blocking drain of raw **Set-1 scancodes** |
| SIGWINCH → re-read winsize | `winsize` #60 polled each tick |
| epoll on signalfd + stdin | 30 ms tick: drain keys, poll size, render |

Scancodes are not characters. A press yields a code; a **release** yields the same
code with bit 7 set — decoding a release as a press would double every keystroke,
so releases are discarded except for shift, whose make/break is tracked across
drains (Set-1 reports shift as its own key rather than modifying the letter). The
`0xE0` prefix for the arrow cluster is carried between bytes of one drain. Only the
keys chakshu actually dispatches on are mapped, plus the printable set filter mode
needs — a full 104-key table would be dead weight in a size-budgeted binary.

Verified under QEMU with HMP `sendkey`: the TUI enters the alt screen, paints, and
`q` exits cleanly (`?25h` / `?1049l`, terminal restored). Pressing `f` then `a`
yields `filter: a_  (Enter: apply, Esc: clear)` — a command key and a letter
decoded independently, so `q` is not passing by coincidence.

### Fixed — `SYS_IOCTL` broke the AGNOS build outright

The v0.7.13 sweep added a kernel-tty-queue flush on the kill path. AGNOS's frozen
syscall surface has no `ioctl` at all, so `SYS_IOCTL` did not resolve and the
`--agnos` target stopped compiling. Now gated behind `#ifndef CYRIUS_TARGET_AGNOS`;
the userspace flush still runs on both.

### Fixed — missing data is now reported as missing, not as zero

AGNOS has no procfs, so every `/proc` read fails there. chakshu's response was
inconsistent and, in one place, dishonest:

- `-p` **aborted** on `/proc/loadavg` (`cannot read`, exit 1). Now prints `n/a`.
- `-p` aborted when `/proc/stat`, `diskstats` or `net/dev` were unreadable. Now
  prints `cpu:  n/a   disk: n/a   net: n/a` and continues via a new
  `snapshot_finish_no_delta()` — the memory line and process table do not depend
  on a delta window and are still worth printing.
- The TUI header rendered an **empty** load field. Now `n/a`, matching `-p`.
- The TUI rendered `cpu: 0%  disk: rd 0 B/s  net: rx 0 B/s` — asserting a
  *measured* idle where nothing was measured, because the `if (sn > 0)` guards left
  the counters at zero and the row printed them. It now follows `-p`'s rule
  exactly: if any of the three sources is unreadable the whole line is `n/a`.

This is a Linux-visible improvement too — a sandbox that hides one of those files
got the same false zeros.

### Fixed — the AGNOS console has no UTF-8 decoder

The footer's `↑↓` are 3-byte UTF-8 and came out as mojibake (`ââ`). On AGNOS the
hint line reads `[up/dn] move` instead; same bindings, legible glyphs. Linux is
unchanged.

### Added — `tests/agnos_qemu.py`, so the AGNOS claim is reproducible

Every other suite here runs on Linux, which is exactly why the AGNOS defects went
unnoticed long enough to be written into the roadmap as working. This harness
builds a GPT/ESP image, boots gnoboot + AGNOS under QEMU with `shu` seeded at
`/bin/shu`, drives the agnsh prompt through the QEMU monitor's `sendkey`, and
asserts on the serial transcript — 17 checks across `-p`, the `n/a` degradation,
the TUI lifecycle, and scancode decoding.

It **skips** cleanly when the host lacks QEMU/OVMF/mtools or the sibling
`agnos`/`agnoshi`/`gnoboot` builds, and is not a CI gate (CI has none of them).
Run it before tagging anything that touches the AGNOS path:

```bash
cyrius build --agnos src/main.cyr build/shu-agnos
python3 tests/agnos_qemu.py build/shu-agnos
```

Half its assertions are negative ("no page-fault kill", "no fabricated zero
rate"), and those pass vacuously against an empty transcript — so a boot that
never reaches the prompt now aborts the run instead of scoring green. Verified
non-vacuous by mutation: reverting the kernel's three stack constants to the old
layout turns 10 checks red, `no page-fault kill` among them by name.

### Known limitation — the process table is empty on AGNOS

Not a chakshu gap: AGNOS has no procfs and no process-enumeration syscall (the
surface offers `getpid`/`spawn`/`waitpid`/`kill` only), so a process table cannot
be built there by any means. Header, memory, identity and the key bindings all
work; the table renders its column header and no rows. Closing this needs a kernel
enumeration primitive upstream.


## [0.9.2] — 2026-08-24 — theming, and `--color auto` that actually decides

### Added — `--theme dark|light|auto`

The light theme is not a re-skin. On a white ground exactly three of the eight ANSI
attributes chakshu uses genuinely fail to read, and the monitor's job is conveying
state at a glance:

| role | dark | light | why |
|---|---|---|---|
| mid band (CPU/MEM warn, `D`/`T` state) | yellow `33` | magenta `35` | yellow on white is the classic low-contrast pair |
| idle state (`I`, kernel threads) | cyan `36` | blue `34` | cyan washes out on white; blue holds |
| pid column | dim `2` | normal `0` | grey-on-white is the least legible combination here |

**Green and red are deliberately identical in both themes**, so the low and high
ends of every band mean the same thing whichever you run. Bold is
background-independent and also unchanged.

Default stays **dark** — it is what shipped, and re-tinting an existing user's
monitor on upgrade would be worse than making them ask for light.

`--theme auto` reads `$COLORFGBG` (`"<fg>;<bg>"`, set by rxvt/konsole and some
others) and treats background 7 or 9-15 as light. Where it is absent — which is
most terminals — it stays dark rather than guessing, which is why the explicit
override exists.

### Fixed — `--color auto` was a synonym for `always`

The flag parsed three values but only two behaved differently: in the TUI, `auto`
and `always` were identical. A user with `NO_COLOR` set, or on `TERM=dumb`, got
escapes anyway. `auto` now disables colour when any of these hold:

- **`NO_COLOR` is set** — presence alone, whatever the value (no-color.org).
- **`TERM` is unset, empty, or `dumb`**.
- **stdout is not a terminal.** Note *stdout*, not stdin: `shu | less -R` leaves
  stdin a TTY while the output is a pipe.

`--color always` still forces colour on, which is the escape hatch when detection
is wrong.

### Note — `--color never` still emits reverse video

The selected row is highlighted with `CSI 7m`/`CSI 0m`, and that stays on with
colour disabled: it is the only way selection is visible on a monochrome terminal.
The contract is *no colour*, not *no escapes*. `tests/MANUAL.md` said otherwise and
has been corrected.

### Verified

- **PTY scenarios 13 and 14** assert this on the wire, which is what makes theming
  checkable at all: light emits blue and no cyan, drops dim, and keeps green
  identical to dark; `NO_COLOR` and `TERM=dumb` emit no colour attribute at all
  while `--color always` overrides both.
- Lean **130/130**, AI **39/39**, smoke PASS on both binaries, PTY **14/14**,
  DCE parity PASS, fmt clean, lint 0 non-cosmetic.
- Whether the light palette *reads better* is a judgement a byte-level test cannot
  make, so it is listed in `tests/MANUAL.md` alongside the assertion that proves
  the palette changed.

## [0.9.1] — 2026-08-24 — GPU telemetry depth: live busy%, VRAM and temperature

The gpu line went from static identity to live readings:

```
before  gpu:  AMD Radeon (PCI 0x1002:0x1638) (3072 MiB)
after   gpu:  AMD Radeon (PCI 0x1002:0x1638)  busy 0%  vram 172/3072 MiB  47°C
```

### Where the numbers come from — and why not from mihi

mihi/ai-hwaccel answers *what accelerators exist* (name, capacity, family, type).
It cannot answer *what the GPU is doing*: ai-hwaccel is a no-exec capability
detector with **no** utilisation, temperature, power or clock surface anywhere in
its 6,273-line bundle (verified, not assumed). Getting live numbers from a vendor
library would mean NVML or ROCm through FFI, which CLAUDE.md forbids in the lean
build.

But the kernel already publishes them as plain text. `amdgpu` exposes
`gpu_busy_percent`, `mem_info_vram_used/total` and hwmon `temp1_input` under
`/sys/class/drm/cardN/device/` — the same shape of interface as `/proc`, read with
open/read/close and no libc. That is chakshu's contract exactly: the kernel ABI is
the interface, identity belongs to mihi, and per-frame deltas are chakshu's job.

### Added

- **`src/gpu.cyr`** — DRM sysfs telemetry: card discovery, live readings, and a
  render helper. No new dependency; the syscalls were already in the lean manifest.
- Live fields in the gpu line for both `shu -p` and the TUI, replacing the static
  capacity when telemetry is available (live used/total is strictly more
  informative than an advertised capacity).

### Devices are matched by PCI id, not by index

mihi's device name embeds the ids (`(PCI 0x1002:0x1638)`) and sysfs publishes the
same pair, so the pairing is exact. This matters on a mixed machine: an NVIDIA card
contributes an entry to mihi's list but publishes no DRM telemetry, so pairing by
position would attribute the AMD card's utilisation to the NVIDIA one. When ids
parse but match no telemetry card, the accelerator is reported as having none —
deliberately **not** falling back to index order, which is the misattribution the
matching exists to prevent.

### Coverage, stated honestly

This works where the driver publishes the nodes. `amdgpu` does. Intel's `i915`/`xe`
do not expose a simple busy percentage (utilisation there lives behind perf/PMU, a
much larger surface). NVIDIA's proprietary driver publishes none of it. A card with
no telemetry renders its identity exactly as before and omits the live fields —
absence is normal and is never surfaced as an error.

### Verified

- Read against real hardware and cross-checked against sysfs: busy 0%,
  vram 172/3072 MiB, temp within a degree of a concurrent `cat` (it is live data).
- **130/130** lean assertions (was 116). The PCI-parsing tests are mutation-checked:
  removing the `0x`-prefix skip fails exactly the two that should.
- New `scripts/smoke.sh` gate asserts the live fields appear **when** the host
  publishes DRM telemetry, and passes cleanly when it does not (CI runners, NVIDIA).

### Fixed during development

- **A `0x`-prefix parsing bug that would have silently disabled all telemetry.**
  mihi renders *both* ids `0x`-prefixed, so a parser starting after the colon reads
  the `0`, stops at the `x`, yields 0, matches no card, and drops the readings with
  no error. Caught by probing real hardware rather than trusting the code path.
- **A smoke gate that could never run.** The new GPU assertion initially grepped
  `$TMPDIR/out` while `-p` is captured to `$TMPDIR/snap`, so the whole block was
  skipped silently — the same dead-gate class the v0.7.13 sweep found in the
  AI-privacy check. Caught by verifying the gate *printed*, not that the suite passed.

## [0.9.0] — 2026-08-24 — perf + size close-out (opens M4)

Every design-spec §8 target is now met, and the one that could not be met has been
revised to a number the architecture can actually hold rather than carried as a
permanent red mark.

| Target | Before | Now |
|---|---|---|
| CPU at 1 Hz (`< 0.5%`) | 0.517% | **0.433–0.500%**, mean 0.473% |
| Memory (`< 8 MB`) | 4.56 MB | **4.56 MB** |
| Cold start (`< 5 ms`) | ~2.0 ms | **~2.0 ms** |
| Lean binary | 596 KB vs a 256 KB target | **622 KB vs a revised 768 KB target** |

### Changed — CPU: the cost was the writes, not the reads

The full table cost 0.517% against 0.467% at `--top 1`, so the residual scaled with
rendered rows. The obvious suspect was the per-row `/proc/<pid>/cmdline` read.

**It wasn't.** Caching those reads (79% hit rate, instrumented) moved the full-table
number *not at all*. What actually cost the time was that each row emitted **~10
separate `write(2)` calls** — one per colour escape, one per padded number, one per
literal — roughly 180 syscalls per frame at 18 visible rows.

- **Each table row is now composed into a buffer and emitted with ONE write**,
  exactly the pattern `_tui_render_status` has always used. Colour handling is
  preserved bit for bit: the same enable/suppress gates decide whether an escape is
  appended, so `--color=never` emits identical bytes.
- **`/proc/<pid>/cmdline` is cached anyway** — a direct-mapped 64-slot cache keyed on
  pid **and comm**. Keying on pid alone would serve a stale cmdline after an `exec`,
  and a wrong one after pid reuse; comm changes in both cases. A frame-count bound
  (30 frames) means even an exec that somehow preserved comm self-corrects rather
  than persisting for the session.

**Recorded honestly:** this is met *at the margin*. Five 60 s windows gave
0.433/0.467/0.483/0.483/0.500% — one sample sits exactly on the line, and a busier
box or a taller terminal could push it back over. Further headroom is available
(batching the whole frame rather than each row) and is not being spent now.

**On measurement:** the earlier 20 s windows were quantised to 0.05% per tick
(`CLK_TCK`=100), which is the same order as the effect being measured — "0.450 vs
0.500" was a one-tick difference, not a signal. All numbers here use 60 s windows,
where one tick is 0.017%.

### Changed — design-spec §8's binary-size target: 256 KB → 768 KB

The 256 KB figure was set at M0, before chakshu took its dependencies, and is not
reachable while the lean monitor links `mihi` (identity probes) and `ai-hwaccel`
(GPU panel). The binary peaked at 861 KB; the single biggest win (−290 KB) came from
fixing two upstream repos to get bayan's 641 KB monolith out of the closure.

No chakshu-side lever remains: the remaining safe stdlib drops total ~25 KB, and
`CYRIUS_DCE=1` has been a parity check rather than an optimizer since cycc 6.5.16 —
it NOPs dead code in place and emits a byte-identical binary. The rest is bulk
inside the mihi/ai-hwaccel dist bundles, which is upstream work.

§8 now states **< 768 KB**, which keeps the headroom the target existed to protect,
with the original 256 KB aspiration and the reason it is unreachable recorded beside
it. The user-facing comparison is unchanged: btop installs at ~1.7 MB, htop more
once ncurses and libc are counted, and `shu` is self-contained with neither.
`shu-ai` is explicitly out of scope — it is the opt-in heavy build.

### Added

- **`tests/MANUAL.md`** — the checks that genuinely need human eyes, each with the
  reason it resists automation: colour legibility (the PTY suite proves escapes were
  *emitted*, not that the result reads), drag-resize under a real window manager (a
  stream of SIGWINCH, not one clean event), terminal state after each exit path
  including the `kill -9` case that cannot be handled, byte-vs-column clipping of
  wide characters, `--watch` against a live producer, and the `?` overlay against a
  real gateway. Anything automatable was left out — the automated suite covers 12
  PTY scenarios already.

### Verified

- Lean `shu`: **116/116**, smoke **PASS** (both binaries), PTY **12/12**, DCE parity
  PASS, fmt clean, lint 0 non-cosmetic.
- AI `shu-ai`: **39/39**, with-logs smoke **PASS**, hoosh-stub smoke **PASS**.
- Frame render verified by reconstructing the screen from cursor-position escapes —
  column alignment, colour bands and clipping unchanged by the row-batching rework.

## [0.8.2] — 2026-08-24 — AI hardening: the live path actually worked, chakshu was misreading it

The last `continue-on-error` step in either workflow is now a **hard gate**. Getting
there meant discovering the reason it never passed was not the reason recorded.

### The recorded blocker was wrong

`ci.yml` carried this for five releases: *"sandhi resolves DNS via fdlopen→libc
getaddrinfo, which does NOT work in a no-libc/sandboxed context."* Verified directly,
and every part of it is false:

- **sandhi never needed libc here.** It has an IPv4-literal fast path
  (`sandhi_net_parse_ipv4`) plus its own UDP DNS resolver, written precisely because
  `fdlopen`/`getaddrinfo` was blocked — there is an archived post-mortem in sandhi
  for exactly this. A numeric `127.0.0.1` URL never touches libc.
- **The transport worked the whole time.** Probing `sandhi_http_post` directly
  against a local stub: connection succeeds, `sandhi_http_status` returns **200**,
  body 78 bytes. A recording stub confirmed `shu-ai` genuinely connects and POSTs.

### The real defect

**`_ai_extract_content` was whitespace-intolerant.** It searched for the fixed
literal `"content":"` — no space. A gateway emitting `"content": "..."` therefore
failed to parse, and that is not an exotic shape: it is Python `json.dumps`' default
output, so it is what the test stub emits, and it is common in pretty-printed
responses.

**And the failure was reported as a transport error.** The extraction miss returned
`-1`, which is `ai_hoosh_explain`'s *transport* code, so a request that connected
and returned 200 printed **"hoosh unreachable"**. That is the most misleading error
this module could produce — it sends you to inspect the network when the gateway
answered correctly. It is also why the true cause went unfound for five releases.

### Fixed

- **`_ai_extract_content` now skips whitespace** around the colon: it locates the
  `"content"` key, skips spaces/tabs/newlines/CRs, expects `:`, skips again, then
  expects the opening quote. Compact and spaced forms both parse.
- **Extraction failure maps to `-3` ("no content field"), not `-1`.** A 200 response
  with an unexpected shape now says exactly that instead of blaming the network.

### Changed — CI

- **`tests/hoosh_stub_smoke.py` promoted from `continue-on-error` to a hard gate.**
  It passes: *"answer surfaced; Bearer + model + path verified"*. **No step in
  either workflow is `continue-on-error` any more.**

### Added — tests

- Five assertions in `ai/tests/chakshu-ai.tcyr` pinning whitespace tolerance:
  space after the colon, compact form, padding on both sides, a newline-and-indent
  after the colon, and an absent `content` field still reported absent.
  Mutation-checked — restoring the old fixed-literal needle fails all of them.

### Note on the runtime-libc posture

The roadmap's second 0.8.2 item — "decide the runtime-libc posture, the fallback
being a chakshu-local raw-HTTP-over-TCP client" — **needs no decision now**. It was
predicated on sandhi being unable to reach a gateway without libc, and that premise
is false: sandhi's literal path and own DNS resolver already cover it. `shu-ai` still
links a sandhi that *can* `dlopen` libc, so it remains not-a-pure-no-libc binary and
the lean `shu` remains pure — but that is a property, not a blocker, and no fallback
client is warranted.

### Fixed — the release-blocking smoke assertion (0.8.1 and 0.8.2 both failed on this)

`scripts/smoke.sh` asserted `--with-logs` exits **2**. That is true only of the lean
`shu`, which refuses the flag. `shu-ai` **accepts** it, falls through to the default
TUI mode, and exits **1** on the non-TTY guard — also correct.

`release.yml` drives that script over **both** binaries (`build/shu`, then
`build/shu-ai` from inside `ai/`), while `ci.yml` only ever ran it against the lean
one. So an assertion true for `shu` and false for `shu-ai` could not fail until a tag
had already been pushed — which is exactly what happened to 0.8.1 and again to 0.8.2.

- The assertion is now **build-aware**: it dispatches on the stderr message
  ("needs the AI build" → expect 2; "not a TTY" → expect 1) and fails loudly if it
  matches neither, rather than hardcoding one binary's exit code.
- **`ci.yml` now runs `scripts/smoke.sh build/shu-ai` too**, mirroring release.
  Whatever release runs, CI runs first. Verified parity across all five gates:
  smoke-on-`shu`, smoke-on-`shu-ai`, PTY, with-logs, hoosh-stub — CI is now a
  superset of release.

### Verified

- Lean `shu`: **116/116**, smoke **PASS**, PTY **12/12**, DCE parity PASS, fmt clean,
  lint 0 non-cosmetic.
- AI `shu-ai`: **39/39** (was 30), with-logs smoke **PASS**, **hoosh-stub smoke PASS**.
- **Release run simulated locally**: both binaries built with `CYRIUS_DCE=1` exactly as
  `release.yml` does, and `scripts/smoke.sh` passed against **each** of them.

## [0.8.1] — 2026-08-24 — `--with-logs`: log + anomaly context in AI prompts

Opt-in, off by default, `shu-ai` only. When set, `--explain` and the `?` overlay
fold recent log lines and recent anomaly events into the prompt, so the model can
reason about what the machine was doing around a process rather than only the
process itself.

### The spec asked for something sakshi cannot do

design-spec §6.2 said "the last N lines from sakshi **for that pid**". That is not
achievable and the spec now says so: sakshi tags no line with a pid — its text
target emits `[<ts_ns>] [LEVEL] <message>` and contains **zero** pid/getpid
references — and each process writes its own log anyway. Rather than fake per-pid
attribution by string-matching the pid number (which collides with any number that
happens to match), this ships **system-level** recent log context and labels it
honestly. The per-event half of the intent is served better by the anomaly ring,
which is genuinely per-event and carries a real severity.

### Added

- **`--with-logs`** — a *modifier*, not a mode. Adds two sections to the prompt:
  - `recent anomalies:` — the newest 3 events from the same ring `--watch` renders
    (v0.8.0), each with its severity label.
  - `recent log:` — the newest 6 lines of a sakshi-format log. Path:
    `$CHAKSHU_LOG_PATH`, else `/var/log/aegis/aegis.log`.
- **`tests/with_logs_smoke.py`** — a **hard** CI gate (not `continue-on-error`).
  It needs no gateway and no libc networking: with hoosh unreachable, `--explain`
  prints the redacted context it *would* have sent, so the prompt is inspectable
  offline. Asserts five secret shapes are stripped, that surrounding context
  survives, and that the flag is genuinely off by default.

### Privacy

Both sections are daemon-authored text that can quote paths, agent ids and rule
names, so **every line passes `ai_redact_cmdline`** — the same widened redactor
`--explain` uses for cmdline (v0.7.13: case-folded, cross-token lookback,
JWT/AWS-key/URL-userinfo shapes). Adding a second, weaker path here would have
quietly reopened the hole that sweep closed. Both sections are hard-capped: the
prompt is a fixed 2048-byte buffer and an unbounded tail would blow it and inflate
token cost.

Verified end-to-end: `--password=hunter2` → `--password=***`,
`postgres://bob:s3cret@db.internal/app` → `postgres://bob:***@db.internal/app`,
JWTs and `AKIA…` keys stripped by shape, `PASSWORD=` caught case-insensitively.

**Known over-redaction, by design.** With the aggressive vocabulary chosen at
v0.7.13, a bare secret-looking word (`token`, `auth`, `session`, …) arms a
cross-token lookback that also redacts the *following* word — so
`token rejected: <jwt>` renders as `token ***`, losing "rejected". That is the
accepted trade from that cut (a redacted benign word costs prompt quality; a missed
secret costs the secret), and the smoke test documents it rather than asserting the
redactor is weaker than it is.

### Fixed

- **`--with-logs` after a mode flag was silently dropped.** `--explain` returns
  from *inside* the arg loop, so a modifier applied at dispatch time never ran:
  `shu-ai --explain 1 --with-logs` ignored the flag. The opt-in is now resolved in
  a **pre-scan** before the main loop, which also makes it order-independent. This
  is the same early-return trap that made `-p --watch` drop the `-p` before v0.8.0.
- **A four-argument helper called with two arguments.** `_ai_env_or(out, cap, name,
  fallback)` writes into a caller buffer and returns a *length*; it was called as
  `_ai_env_or(name, fallback)`, so a string literal was used as the output buffer
  with the fallback pointer as its capacity — an immediate **SIGSEGV** on every
  `--with-logs` run. Caught by running the feature, not by the compiler.

### Changed

- **Lean `shu` refuses `--with-logs` with exit 2** rather than accepting a flag
  that cannot do anything there — the lean build assembles no prompts at all.

### Added — CI

- **A format gate.** chakshu had none while its siblings did, and real drift had
  accumulated unnoticed in `src/processes.cyr` and `src/tui.cyr` (both from the
  v0.7.15 sampling rework). Now `cyrius fmt --check` runs over `src/`, `tests/`,
  `ai/` and `ai/tests/`. Canonical continuation indent is 2 spaces per open paren —
  *not* alignment to the open paren, which is the habit that produced the drift.

### Verified

- Lean `shu`: **116/116**, smoke **PASS**, PTY **12/12**, DCE parity PASS, lint 0
  non-cosmetic, fmt clean.
- AI `shu-ai`: **30/30** (was 21 — +9 opt-in assertions), with-logs smoke **PASS**.

## [0.8.0] — 2026-08-24 — `--watch`: the anomaly stream (closes M3)

`shu --watch` tails aegis's security-event stream and renders it live. This closes
M3 — a user can now see flagged events on the machine they are monitoring.

### The spec's premise was false, and is corrected

design-spec §6.4 said "`aegis` and `phylax` already publish events" and left the
transport "TBD — sandhi pub/sub or polling the relevant hoosh/phylax HTTP
endpoint". Verified against source before building; all three claims were wrong:

- **aegis did not publish.** Through 1.1.6 its daemon was a stub
  (`println("aegis ready")`, return 0) and the codebase contained **zero**
  `sys_write`/`sys_socket`/`sys_bind` calls — every `sys_open` was `O_RDONLY`. It
  could *serialize* an event but never wrote the bytes anywhere.
- **phylax does not publish.** Its Unix socket is a scan RPC: send a path, get
  `{"findings":N,"status":"ok"}`, connection closed. A second connection gets no
  unsolicited bytes.
- **"sandhi pub/sub" does not exist** — no subscribe/topic/listen surface at all.

Building against that sentence would have produced a panel with no source, so the
producer was fixed first: **aegis 1.1.7** adds an append-only NDJSON event sink
(`aegis_set_event_sink`, `AEGIS_EVENT_LOG`). §6.4 is rewritten to describe what
exists.

### Added

- **`--watch [PATH]`** — tails an append-only NDJSON event file and renders events
  newest-first with severity. Path resolution: the argument, then
  `$CHAKSHU_WATCH_PATH`, then `/var/log/aegis/events.jsonl`.
  - **TTY** → a live full-screen panel that follows the stream, reusing `tui_run`'s
    setup, epoll loop, key handling and teardown. It costs *less* per frame than
    the process table because it never walks `/proc`, so v0.7.15's
    one-walk-per-frame invariant is preserved by construction.
  - **Non-TTY** → a deterministic, escape-free dump, the `-p` posture of §2.2. This
    is what makes the mode assertable in CI without a pseudo-terminal.
- **`src/watch.cyr`** — record model, field reader, ring, and tail reader.

### Changed — `--watch` ships in the LEAN `shu`, not `shu-ai`

The spec placed it in `shu-ai` alongside `--explain`. That was written assuming a
network transport. Tailing a local file needs no libc, no network and no new
dependency — `SYS_LSEEK` and open/read/close are already in the lean manifest — so
the subscription lives in the lean binary and only AI *triage* stays in `shu-ai`.

`--watch` therefore works on a pure no-libc AGNOS host where `shu-ai` cannot run at
all (sandhi dlopens libc). This **strengthens** "AI is opt-in at the binary level":
reading a file another process wrote is not a network reach, and the CI gate that
scans the lean manifest for transport modules is untouched.

- **`--watch` now accumulates like `-p` instead of returning from mid-loop.** The
  old stub short-circuited inside the arg loop, so `-p --watch` silently dropped the
  `-p` and `--watch --rate 2` never parsed `--rate`. Combining `--watch` with `-p`
  or `--pid` is now rejected with exit 2 rather than half-honoured (the R24 lesson).

### Design notes

- **No JSON parser is linked.** The lean build spent v0.7.14 getting the 641 KB
  bayan monolith *out* of its closure; pulling it back for five string fields would
  cost more than this whole module. `watch_json_field` is a deliberately minimal
  field reader for a flat record shape aegis controls — it builds a `"key":`  needle
  so a key name appearing inside a *value* cannot shadow the real key, and it is
  pinned by tests rather than sold as a JSON parser.
- **Events are scrubbed on ingest.** Records are written by another process and can
  carry attacker-influenced text (a filename, a rule name), so every C0 byte and DEL
  becomes `?` before it can reach the terminal — the same defect class fixed for
  `/proc` cmdline and comm in v0.7.13.
- **Truncation and rotation are handled.** If the file is shorter than the last
  offset the producer rotated or restarted it, so the reader resets to the beginning
  rather than splicing the tail of an old record onto the head of a new one.
- **Partial records are carried, not dropped.** ⚠ *Corrected at v0.9.4: this was not true as written. The carry buffer was 512 B against a 4096 B read window, so a record straddling a read boundary was ERASED — not truncated — with no counter and no stderr. Measured 23.7% loss on a mixed-size stream. Fixed in v0.9.4; see that entry.* A `read(2)` can land mid-record even
  though aegis writes atomically, so the unconsumed remainder is prepended to the
  next read.

### Verified

- Lean `shu`: **116/116** (was 81 — +35 assertions), `scripts/smoke.sh` **PASS**
  (+5 new `--watch` gates), `tests/integration_smoke.py` **12/12** (+1 scenario),
  DCE parity PASS, lint 0 non-cosmetic.
- AI `shu-ai`: **21/21**.
- **End-to-end against a real producer**: aegis 1.1.7 wrote three records; `shu
  --watch` rendered all three newest-first with correct severities and clock times.
- **Live follow proven under a PTY**: with the panel open, a record appended to the
  file appeared without a restart.
- Error paths: missing sink → exit 1 with actionable stderr and nothing on stdout;
  malformed line skipped and the stream keeps going; pipe output escape-free.

### Note on scope

This ships the **consumer**, and aegis 1.1.7 ships the **producer mechanism**.
aegis's own daemon still reports no events of its own — the sink fires for anything
calling `aegis_report_event`, and wiring real detection into its daemon loop remains
open upstream work. `--watch` against an empty or absent sink renders an empty
stream, which is the correct behaviour, not a failure.

## [0.7.15] — 2026-08-24 — one /proc walk per frame, and a forward-only roadmap

### Changed — TUI sampling

- **The TUI took TWO full `/proc` walks per frame.** Every render ran
  `processes_sample1()` → `sleep_ms(100)` → `processes_sample2()` — seeding a tick
  map, sleeping, then walking again — to measure a 100 ms window inside a 1000 ms
  refresh interval. At 1 Hz with 281 processes that was ~562 per-pid `stat` reads
  per second. Worse, `_tui_dispatch_key` re-renders on **every keypress**, so each
  keystroke paid a 100 ms sleep plus two full walks before the frame repainted.
- **Now one walk per frame, differenced against the previous frame.** New
  `processes_sample_delta()` in `src/processes.cyr` walks once and diffs each pid
  against the prior frame's ticks, recording the current ones as it goes. It uses
  **two tick maps that swap** rather than updating one in place: overwriting the
  map mid-walk would destroy the baseline it is still reading, and a single map
  never sheds entries for exited pids — with pid reuse a stale entry becomes a
  wrong baseline. Swapping a freshly-built map in each frame bounds it to the
  live set exactly. Verified with an instrumented build: **13 walks over 12 s at
  1 Hz** — one per frame plus the first-frame seed.
- **The delta window is now the real elapsed time**, not a fixed 100 ms. That is
  both cheaper and more accurate: it matches the interval the user is actually
  watching, the same reason htop samples over its whole refresh period. A repaint
  arriving sooner than `TUI_MIN_SAMPLE_MS` (200 ms) reuses the cached figures
  instead of dividing by a near-zero window — so keystrokes are now instant
  rather than costing 100 ms and two walks.
- **`shu -p` is deliberately unchanged**, still two samples over a 100 ms window:
  a one-shot snapshot has no previous frame to difference against.
- **Static identity facts are probed once.** `MemTotal` cannot change while the
  process runs, yet `/proc/meminfo` (1.6 KB) was read and parsed **twice** per
  frame — once for total, once for available. Total is now cached.
- The insertion sort was factored into a shared `_proc_sort()` used by both the
  one-shot and rolling samplers; no behaviour change.

### Performance — §8 audit

Measured under a real PTY at `--rate 1` over 20 s, 281 processes, 16-core box.

| target | before | after |
|---|---|---|
| Memory `< 8 MB` steady | 4.49 MB | **4.49 MB — MET** |
| Cold start `< 5 ms` | ~1.6 ms | **~1.6 ms — MET** |
| CPU `< 0.5%` at 1 Hz | 0.650% | **0.549% — still over** |

CPU improved 15.5% but has **not** met the target, and the reason is now measured
rather than guessed: at `--top 1` it is **0.466%**, i.e. under target, so the
residual cost scales with the number of visible rows — the per-row `cmdline` read
and the render itself, not the `/proc` walk. Halving the walks bought less than
expected because the walk was never the dominant term. Carried to **0.9.0** with
two named options: cache `cmdline` per pid across frames, or accept that the
target implies a smaller table than a 281-process box shows.

### Changed — documentation

- **`docs/development/roadmap.md` rewritten to be forward-looking only** (200 →
  150 lines). All shipped history was removed — that is what `CHANGELOG.md` is
  for, and duplicating it there had already produced stale claims (the size
  budget line still read "~1.38 MB — over budget" three releases after that
  stopped being true, and the GPU item still cited an ai-hwaccel pin freed at
  0.7.14).
- The remaining path to v1.0 is now **batched into concrete releases** rather
  than open-ended milestones: **0.8.0** `--watch` (closes M3), **0.8.1**
  `--with-logs`, **0.8.2** AI hardening, **0.9.0** perf + size close-out,
  **0.9.1** GPU depth, **0.9.2** theming, **0.9.3** AGNOS parity, **1.0.0** ship.
  21 open items, each under the release that carries it, each with its gate.
- Standing constraints (no libc/FFI in lean `shu`, AI opt-in at the binary level,
  prompt privacy, version-bump discipline) are stated once at the end as binding
  on every release, rather than repeated per milestone.

### Verified

- Lean `shu`: build clean, **81/81**, smoke **PASS**, PTY **11/11**, DCE parity
  PASS, lint 0 non-cosmetic, `-p` stderr 0 bytes, `shu --version` → `chakshu 0.7.15`.
- `shu -p` output is field-for-field unchanged, confirming the sampling rework is
  confined to the TUI path.

## [0.7.14] — 2026-08-24 — the bayan monolith comes out: lean `shu` drops 33.7%

Dependency-pin cut, no chakshu source change. Picks up the two upstream releases that
close the P-1 sweep's last open item — the lean binary was linking all **641 KB** of the
bayan bundle (json + toml + cyml + csv + base64 + bigint + u128 + yaml + pdf) to satisfy
**seven JSON calls** it never reaches.

**Lean `shu`: 861,536 B → 571,480 B — −290,056 B (−33.7%).** `.bss` 145,144 → 142,072.
`shu-ai`: 3,179,096 B → 3,175,000 B.

### Changed

- **ai-hwaccel `2.3.18` → `2.3.19`** (both manifests). Upstream moved its 11 `json_v_*`
  call sites onto the canonical `bayan_json_v_*` names and swapped `bayan` in
  `[deps].stdlib` for a focused `[deps.bayan] modules = ["dist/bayan-json.cyr"]`
  (100,309 B vs 641,083 B). The bare aliases it had been calling ship **only** in the
  monolith, which is what forced every consumer to link the whole bundle.
- **mihi `1.2.4` → `1.2.5`** (both manifests). Dropped `bayan` from `[deps].stdlib` —
  it was cover for ai-hwaccel's bundled `registry_to_json` path; mihi's own source
  references zero bayan/json symbols.
- **`"bayan"` removed from the lean `[deps].stdlib`** (23 → 22 modules). With both
  sidecars clean, nothing asks for the monolith any more, and a clean `cyrius deps`
  vendors only `lib/bayan-json.cyr`. chakshu declares **no** bayan dep of its own — it
  arrives transitively through ai-hwaccel and is commit-pinned in `cyrius.lock`.

### Added

- **`[deps.bayan]` pinned to the FULL bundle in `ai/cyrius.cyml` only.** The AI chain is
  the one place that genuinely needs the monolith: cyrius auto-resolves it for `ws` /
  `sigil` / `tls`, which call functions carved out of the stdlib at v6.1.25. Without a
  direct declaration the AI build vendored **both** `bayan.cyr` (for the TLS chain) and
  `bayan-json.cyr` (transitively from ai-hwaccel), producing five duplicate-symbol
  warnings and a **+62 KB** binary. Declaring bayan directly at `dist/bayan.cyr`
  overrides ai-hwaccel's transitive sublib pin, so exactly one bayan lands.

### Verified

- Lean `shu`: build clean, `tests/chakshu.tcyr` **81/81**, `scripts/smoke.sh` **PASS**,
  `tests/integration_smoke.py` **11/11**, DCE parity PASS, `-p` stderr **0 bytes**, GPU
  line intact, `shu --version` reports `chakshu 0.7.14`.
- AI `shu-ai`: build clean (only the two pre-existing benign warnings — sigil's
  `uname_release` duplicate and the unreachable `random_bytes`), `chakshu-ai.tcyr`
  **21/21**.
- Design-spec §8 (`< 256 KB`): now **~2.2× over**, down from ~3.4×. The remaining safe
  chakshu-side drops (`bench`, `freelist`, `tagged`, `slice`) total only ~25 KB, so §8
  still needs revising or further upstream work — see
  [`docs/development/p1-sweep-findings.md`](docs/development/p1-sweep-findings.md).

## [0.7.13] — 2026-08-24 — P-1 sweep: audit, hardening, optimization, security

A **P-1 audit, refactor, hardening, optimization and security sweep** with repairs —
not a feature cut. Scope is the whole tree rather than a milestone slice. The audit
covered seven dimensions (memory/bounds, error handling, security/privacy,
signal+resource hygiene, binary size, performance, test coverage); every finding was
adversarially re-verified against a real build before being acted on, and 10 of 58
candidate findings were refuted and dropped. Tests: lean **64 → 77**, AI **13 → 21**,
PTY **7 → 9**.

### Security

- **Untrusted `/proc` bytes reached the terminal and the LLM prompt unfiltered.**
  `/proc/<pid>/cmdline` and `/proc/<pid>/stat`'s `comm` are fully attacker-controlled
  (argv rewrite, `prctl(PR_SET_NAME)`), and this kernel does **not** escape `comm`
  inside the parens. The only transform was NUL→space, so raw `0x1B`/`0x0A` flowed to
  stdout, the alt-screen, and `src/ai.cyr`'s prompt. **Reproduced**: one unprivileged
  process produced *two* output lines from `shu -p`, the second a syntactically perfect
  forged table row (`999 R 100 99 fake-root-shell`), with live `^[[31m` escapes on the
  wire — also a design-spec §2 violation ("plain mode … no terminfo escapes"). Now
  scrubbed at the two choke points: `_proc_read_cmdline` (`src/processes.cyr`) and the
  comm copy in `proc_pid_stat_parse` (`src/proc.cyr`). NUL still maps to space (it is
  argv's separator, and reordering would collapse tokens and blind the redactor); every
  other C0 byte and DEL becomes `?`; bytes ≥ 0x80 pass through so UTF-8 survives.
- **The secret redactor missed the two most common real credential shapes.** The
  pattern `[Pp]assword|[Tt]oken|[Ss]ecret|[Kk][Ee][Yy]|[Pp]asswd` case-folded only the
  *leading* letter, so `PASSWORD=`, `TOKEN=`, `SECRET=`, `PASSWD=` and
  `MYSQL_ROOT_PASSWORD=` shipped their values verbatim to hoosh. Separately, only
  `key=value` was ever examined, so `psql --password hunter2` (value in the *next*
  token), JWTs, `AKIA…` keys and `postgres://user:pass@host` all passed through whole.
  Now `(?i)`-folded with a deliberately **wide** vocabulary (`password|passwd|secret|
  token|key|auth|bearer|credential|api|session`), plus a cross-token lookback for
  space-separated values and shape rules for JWT / AWS key-id / URL userinfo. The wide
  vocabulary over-redacts some benign arguments (`monkey` matches `key`) — an accepted
  trade: a redacted benign token costs prompt quality, a missed secret costs the secret.
  URL userinfo redacts only the password, keeping scheme/user/host as useful context.
- **Kill confirm was bypassable by typeahead.** A single `write(pty, "ky")` burst sent
  SIGTERM with the prompt never drawn — `tui_run`'s drain loop dispatches every buffered
  byte in one pass, so `k` armed CONFIRM and `y` answered it in the same tick. It also
  fired from ordinary typing (`risky` in filter mode) and from pasted text. Entering
  CONFIRM now flushes both the userspace readahead **and** the kernel tty queue
  (`TCFLSH`/`TCIFLUSH` — flushing only userspace is insufficient), and a 250 ms dwell
  treats anything arriving sooner as typeahead and cancels. Verified both directions:
  the burst no longer kills, and human-paced `k` … `y` still does.

### Fixed

- **~44 KB/frame memory leak in the TUI (design-spec §8 breach).** `processes_sample1`
  and `processes_sample2` each called `dir_list()` per frame, which `str_clone()`s every
  `/proc` entry out of a `Vec` — and cyrius's allocator is a **bump allocator with no
  free**. **Measured over 400 frames**: RSS climbed 4,556 → 12,748 kB, blowing the 8 MB
  budget in ~90 s of ordinary use. Now uses `dir_list_into()` with buffers allocated
  once, plus a hoisted `str_from("/proc")` (it allocated a 16-byte header per call).
  **Measured after: flat at 4,900 kB across the same 400 frames.** On overflow it
  degrades to a clamped copy rather than the empty table `dir_list_into`'s error return
  would produce — a truncated view is never worse than a blank one. `processes_sample2`
  also now calls `_proc_ensure_init()`, which it never did (it relied on sample1 first).
- **The monitor omitted the busiest process on busy hosts.** The `/proc` walk breaks at
  `PROC_MAX` *before* the sort runs, so above that ceiling the table was an arbitrary
  1024-process prefix — the exact thing the tool exists to surface could be missing
  (reproduced upstream on a 1197-proc box: a 103%-CPU burner absent from `-p --top 5`,
  three of five rows being 0% kernel threads). `PROC_MAX` **1024 → 8192**, hard-coupled
  to `_tui_filtered_idx`, which is indexed without a bounds check. This deliberately
  forfeits a measured −57,344 B binary saving (shrinking that array instead); on AGNOS
  servers >1024 processes is ordinary and correctness wins.
- **Negative transfer rates.** `_snap_print_rate_bps` had no sign test, so a counter
  going backwards — an interface or disk disappearing between the two samples — printed
  `net: rx -8665120 B/s` on the `-p` contract line. Clamped at the single choke point
  all eight rate values flow through.
- **Silent sentinels rendered as confident facts.** `mihi_uptime_secs()` returning −1
  rendered `up: 0d 00:00`; `mihi_cpu_count()` returning −1 rendered `(-1 cores)`. Both
  now render `--d --:--` / `unknown cores` with no exit-code change — a bad field must
  not discard an otherwise good snapshot.
- **Truncated `/proc/diskstats` reported stale totals as current.** An early `return 0`
  on a mid-line truncation skipped both `store64`s, so the caller kept its previous
  out-param values *and* got a success code. Now `break`s and stores the partial totals,
  matching what `proc_netdev_agg` already did.
- **Focus panel could render the previous frame's data as current.** `status_buf` was
  NUL-terminated only when the read succeeded, but the three `proc_meminfo_field` parses
  ran unconditionally over that reused stack buffer. Now init-then-guard, mirroring the
  shape already shipping in `src/ai.cyr`.
- **`proc_pid_stat_parse` left `out_rec` uninitialised on its three early returns**, so
  a caller ignoring the rc would `strlen()` past the 48-byte record and write raw stack
  bytes to the terminal. Not reachable through today's procfs — hardening.
- **Three stderr diagnostics silently lost their newline** (hand-counted lengths of
  42/47/45 against actual 43/48/46) — a design-spec §9 violation, and the same trap
  `cli.cyr` already warns has "bitten us twice". Now `eprintln()`, which uses `strlen`.
- **`shu -p --pid N` silently discarded `--pid`** while a *bad* pid still exited 1 via
  the parse-time probe — the flag was half-honoured. Now rejected with exit 2.

### Performance

- **Sort rewritten to shift-hole insertion.** The previous form swapped adjacent records
  with **three** `memcpy(48)` calls per step, and `lib/string.cyr`'s memcpy is a byte
  loop — 144 bytes moved one at a time per shift. Lifting the record into a hole once
  costs one memcpy per step (~2.85× faster, measured upstream). Output is byte-identical
  and stability is preserved by the same strict `> 0` test. This matters far more now
  that `PROC_MAX` is 8192, where the old form cost roughly 1.5 s on `--sort mem`.

### Added — tests

- **Sort-comparator units** (`tests/chakshu.tcyr`). Sort *direction* had zero coverage:
  mutation-testing showed that inverting the CPU and MEM comparators left smoke, the
  unit suite and the PTY suite **all green** while the busiest process vanished. Confirmed
  during this cut — `scripts/smoke.sh` still passes on the inverted mutant; the new units
  fail it.
- **Control-byte comm assertions**, pinning that no C0/DEL byte survives the parser. The
  existing comm assertions were printable-only. Verified non-vacuous: reverting the scrub
  produces 4 failures.
- **Seven redaction assertions** (`ai/tests/chakshu-ai.tcyr`) covering uppercase keys,
  compound env keys, space-separated values, JWT/AWS/URL-userinfo shapes, plus two
  over-fire pins so the new lookback cannot swallow a following benign token. All seven
  **failed before** the fix.
- **PTY scenarios 8 and 9** — the `ky` typeahead burst must not kill, and human-paced
  `k`/`y` must. Scenario 8 fails against the pre-fix binary and passes against the fixed
  one; scenario 9 guards against "fixing" the bypass by breaking the real kill. Both gate
  on the alt-screen escape rather than a sleep, so they do not race startup.
- **Deleted a vacuous test.** `tests/chakshu.tcyr`'s "version string shape" group declared
  its own `var v = "chakshu 0.3.0"` and asserted the prefix and length *of that literal* —
  it passed unchanged when the literal was replaced with `"chakshu 99.99.99-BOGUS"`, and
  could never see `CHAKSHU_VERSION` (the suite includes only `proc.cyr` + `darshana.cyr`).
  The real cross-file invariant is already enforced by `ci.yml`'s version-consistency step.

### Fixed — second pass (every remaining P-1 finding)

- **uid spoofing into the focus panel *and* the AI prompt.** `proc_meminfo_field` used an
  unanchored `strstr`, and `/proc/<pid>/status` opens with `Name:\t<comm>` where comm is
  attacker-controlled via `prctl(PR_SET_NAME)`. A process renamed `Uid:0` planted a match
  at offset 6 that beat the real `Uid:` line at offset 98 — reproduced live against a
  running process. Now line-anchored (`proc_line_field`), fixing every caller at once,
  including the prompt that would otherwise have told the model a normal process was root.
- **Silent `/proc` truncation.** `file_read_all` stops at the cap and returns the short
  count as *success*, so an oversized file was half-parsed with no indication. **Measured**:
  a 200-interface `/proc/net/dev` aggregated only 65 interfaces at the old 8 KiB cap —
  rx 65,000,000 against a true 200,000,000, a 67% undercount. Scratch buffers moved to
  64 KiB heap allocations made once (locals are 1 byte/element, so a 64 KiB local would be
  64 KiB of *stack* per frame and trip the CI gate), plus a `proc_truncated()` mark.
  Callers consume partial data and never fail — refusing to run on a big host would be
  strictly worse than an approximate rate.
- **`kill` was inert while the `?` overlay was open.** The overlay parked in a bare
  `read(0,…,1)` while the TUI's signalfd had HUP/INT/TERM `SIG_BLOCK`ed and nothing drained
  it, so the process looked hung and only SIGKILL ended it. Now polls stdin *and* the
  signalfd, returning a sentinel so teardown runs through `tui_run` — tearing down inside
  the overlay would skip `tty_close_signalfd` and strand the mask. A signal also now
  cancels an in-flight streamed answer. Verified: pre-fix ignored SIGTERM, post-fix exits.
- **Degraded launch was unkillable.** The signalfds are opened *before* `epoll_create`; if
  that failed we fell through to the blocking-stdin loop with signals still blocked.
  Reproduced at `ulimit -n 5`: pre-fix required SIGKILL and left the terminal raw and in
  the alt-screen, post-fix honours SIGTERM.
- **`mihi_mem_free()` −1 rendered `61192 MiB used / 61192 MiB total`** — a fully-consumed
  machine, exit 0, empty stderr. Guarded at all three sites. The `ai.cyr` site was the
  worst: the sentinel became a fabricated OOM premise for the model's answer.
- **7-digit PIDs overflowed the table row.** `avail = _tui_cols - 21` hardcoded a 6-digit
  pid column, but `_proc_print_int_pad` pads without truncating and this box ships
  `pid_max = 4194304`. The row came out one column too wide, wrapped, and scrolled the
  header off — the exact failure the hardcoded 21 was introduced to fix, one `pid_max`
  bump later. Now derived per row.

### Fixed — CI gates that were not gating

- **The AI-privacy scan had never executed.** It was wrapped in `if [ -d src/ai ]`, but the
  AI module landed at M3 as the *file* `src/ai.cyr` — so the most privacy-critical gate in
  the repo was dead scaffolding for five releases. Re-pointed at the real paths, with the
  env allowlist keyed on the *argument* (`getenv(name)` + `CHAKSHU_*`) rather than on
  function names, which a clean tree would have failed.
- **Added a binary-level AI-opt-in gate.** CLAUDE.md's "the lean `shu` cannot reach the
  network at all" had zero enforcement. The lean manifest is now scanned for transport
  modules — note `sandhi` is consumed as a **stdlib** entry, so scanning `[deps.*]` tables
  alone misses it entirely.
- **The large-buffer gate compared element counts against a byte threshold** and printed
  `NR` (cumulative across the glob) instead of `FNR`, so every reported line number after
  the first file was wrong. Now scope-aware — module-scope `var X[N]` is N×8 bytes,
  function-local is N×1, measured on 6.5.35 — with a visible `# bigbuf-ok:` escape hatch.
  It immediately caught `_tui_filtered_idx` at exactly 65,536 B, now an annotated reviewed
  exemption rather than a quietly raised threshold.

### Fixed

- **Signal-mask leak in the TUI teardown (`src/tui.cyr`).** `tui_run` opens two
  signalfds through darshana's `tty_open_signalfd`, which does a **`SIG_BLOCK`
  before creating the fd**. The teardown closed them with a bare `file_close()`,
  which releases the descriptor but **not** the mask — leaving `SIGHUP`/`SIGINT`/
  `SIGTERM` and `SIGWINCH` blocked for the rest of the process. Now torn down with
  `tty_close_signalfd(fd, sigmask)`, darshana's teardown counterpart, which closes
  **and** `SIG_UNBLOCK`s, passed the same mask the matching open was given. It
  unblocks-what-was-blocked rather than save/restore, which is what this site needs:
  chakshu holds two signalfds at once, and a `SIG_SETMASK` restore would have the
  first close stomp the second one's block.

  Measured, reading `SigBlk` from `/proc/self/status`:

  | Stage | `SigBlk` |
  |---|---|
  | before any open | `0x0000000000000000` |
  | both signalfds held | `0x0000000008004003` (HUP\|INT\|TERM\|WINCH) |
  | **after bare `file_close`** (the pre-fix path) | `0x0000000008004003` — **leaked** |
  | after `tty_close_signalfd` ×2 (the fix) | `0x0000000000000000` |

  The leak was **latent, not live**: `tui_run` returns straight to `main`, which
  exits, and the kernel discards the mask with the process. It becomes a real defect
  the moment `tui_run` returns to anything that keeps running — `--watch` is the
  obvious candidate — and a blocked mask also survives `execve`. Audited for other
  exit paths: the two early `return EXIT_ERR`s both precede the signalfd opens, and
  there is no direct `syscall(60)` anywhere in `src/`, so the single teardown site is
  exhaustive. darshana 1.0.0's `tty_close_signalfd` docstring names chakshu's
  two-signalfd pattern as the case it was written for.

### Added

- **Regression coverage for the above, at both levels.** `tests/chakshu.tcyr` gains a
  `signalfd teardown — SIG_BLOCK must not leak` group (**57 → 64 assertions**) that
  pins darshana's block/unblock contract against the live kernel: `SigBlk` clear
  before the open, non-clear while an fd is held, clear again after
  `tty_close_signalfd`, for both the EXIT and WINCH masks. Because that guards the
  *mechanism* rather than the call site, `ci.yml`'s pattern scan also now fails on
  `file_close(sfd…)` anywhere in `src/` — verified to fire on the pre-fix line and
  to pass on the fixed source.

### Known / carried forward

- **Lean `shu` is 861,536 B** against design-spec §8's `< 256 KB` (~3.4× over). The
  biggest lever is **−290,040 B (−33.7%)** → **571,496 B**, measured by substituting
  bayan's `dist/bayan-json.cyr` (100,309 B) for the monolithic `bayan.cyr` (641,083 B),
  with 81/81 still green. **bayan already ships nine focused sublibs**, so no refactor is
  required — what blocks it is that (a) mihi's sidecar declares `bayan` while referencing
  zero bayan symbols, and (b) ai-hwaccel calls the bare compat aliases (`json_v_*`) that
  only the monolith exports, not the namespaced `bayan_json_v_*` the sublib provides.
  Two small upstream fixes, detailed in
  [`docs/development/p1-sweep-findings.md`](docs/development/p1-sweep-findings.md).
  Note chakshu's own manifest is a red herring: dropping `"bayan"` from `[deps].stdlib`
  saves **16 bytes**, since the sidecars re-vendor it regardless.
- **Nothing else from the sweep is deferred.** Every P-1 finding that chakshu can fix
  from this repo is fixed; the full verified plan, including the "deliberately not doing"
  list so a future sweep does not re-litigate closed items, is checked in at
  [`docs/development/p1-sweep-findings.md`](docs/development/p1-sweep-findings.md).

## [0.7.12] — 2026-08-24 — Interim refresh: Cyrius 6.5.35 + darshana 1.0.0 + mihi 1.2.4 + ai-hwaccel 2.3.18

Toolchain/dependency refresh — no new feature surface at the chakshu CLI. Resolves
the manifest pin drift again (both manifests pinned `6.4.66`; the installed wrapper
is `6.5.35`) and pulls every dependency to its current tag. **The `shu-ai` size
regression filed at 0.7.11 is fixed by this toolchain jump** — the AI build falls
from ~15.49 MB to ~3.02 MB. Both builds compile clean and pass; version reports
`chakshu 0.7.12`. No chakshu source changes were required by any of the five bumps.

### Changed

- **Cyrius toolchain pin `6.4.66` → `6.5.35`** — in **both** manifests (`cyrius.cyml`
  lean `shu`, `ai/cyrius.cyml` `shu-ai`). Every stdlib module both manifests declare
  still resolves under 6.5.35 by the same name: the whole 6.4.66 → 6.5.35 stdlib
  file-list diff is **two additions and zero removals** (`async_macos.cyr`,
  `thread_macos.cyr`). `unicode` is still the directory-style module, and `sandhi`
  is still shipped folded-in as `lib/sandhi.cyr` (1.9.0 → 1.9.10, public fn surface
  836 → 836) — so no repeat of the `json`→`bayan` / `agnosys`→`sys` class of break.
  The two genuinely breaking upstream changes in the window both miss chakshu:
  `bayan_json_v_parse_str` → `_buf` (chakshu and all four vendored bundles reference
  zero `bayan_*` symbols) and the 6.5.1 promotion of wrong-arity calls from warning
  to hard error (zero mismatches — the clean build is the proof).
- **darshana `0.9.0` → `1.0.0`** (both manifests) — darshana's **v1.0 API freeze**
  (its ADR 0003). Bundle bodies are identical to 0.9.4; the substance of the span is
  0.9.1 (its own pin → 6.5.35), 0.9.2 (aarch64 `SYS_IOCTL` fix), 0.9.3 (two
  deliberate pre-freeze breaks) and 0.9.4 (docs/example only). Both 0.9.3 breaks hit
  **zero** chakshu call sites — chakshu calls no `_buf` composer (color stays in
  `src/tui.cyr`'s own theme path) and no `AGNOS_*` constant. All 15 symbols chakshu
  does use are in ADR 0003's frozen tables at identical arity and constant values.
- **mihi `1.2.1` → `1.2.4`** (both manifests) — **not a mechanical pin move.** mihi
  1.2.2 advanced its own transitive ai-hwaccel pin to `2.3.18` and took on a `sakshi`
  requirement: `_mihi_gpu_ensure()` clamps the sakshi log level to `SK_WARN` around
  its one `registry_detect_no_exec()` call, because ai-hwaccel 2.3.x logs
  `detect: profiles=N` at the default `SK_INFO` and would otherwise scribble on
  stderr mid-TUI-frame. 1.2.3 hardened the shared `/proc` read path (looped reads,
  bounded EINTR retry, truncation now fatal for meminfo/uptime/os-release) —
  chakshu's 8192-byte scratch buffers sit well clear of every limit. 1.2.4 added an
  aarch64 device-tree arm to `mihi_cpu_model` and an AGNOS `sysinfo` arm to
  `mihi_mem_free`, the latter fixing a permanent `-1` that `shu -p --agnos` had been
  subtracting in its used-memory line. The identity/static probe API chakshu reads
  is unchanged; all 13 symbols re-verified arity-identical.
- **ai-hwaccel `2.2.6` → `2.3.18`** (both manifests) — **the held pin finally moves.**
  The tracking rule is unchanged, not suspended: the pin follows *mihi's*
  `[deps.ai-hwaccel]` tag, and it sat at 2.2.6 for four cuts precisely because mihi
  still pinned 2.2.6. mihi 1.2.4 pins 2.3.18, so chakshu follows. **Both pins must
  move together** — 2.3.18 against mihi 1.2.1 compiles but leaks the `detect:` line
  to stderr. The span crosses four deliberate symbol de-collisions (2.3.13 `ERR_*` →
  `HWA_ERR_*`; 2.3.14 `registry_new` → `hw_registry_new`; 2.3.18 `BACKEND_COUNT` →
  `AIHW_BACKEND_COUNT`, `Backend` → `AiHwBackend`, `path_exists` → `aihw_path_exists`);
  chakshu references none of them — it reaches this surface only via `mihi_gpu_*`.
  All nine structs are byte-identical, so the concatenated bundle stays ABI-consistent.
- **niyama `1.0.6` → `1.0.7`** (`ai/cyrius.cyml`) — a **pin-only** release: niyama's
  own cyrius pin moved 6.4.64 → 6.5.29 with zero engine source changes, and
  `dist/niyama.cyr` is byte-identical to 1.0.6 apart from its version header. The two
  symbols `src/ai.cyr` calls (`niyama_re2_compile`, `niyama_re2_search`) are unchanged.

### Added

- **`sakshi` declared in the lean root `[deps].stdlib`.** It is genuinely reachable in
  the lean monitor — `src/snapshot.cyr` and `src/tui.cyr` call `mihi_gpu_count()`
  unconditionally, which routes through mihi 1.2.4's sakshi level clamp — so DCE
  cannot drop it. It already arrives transitively via the `dist/*.deps` sidecars that
  mihi 1.2.4 and ai-hwaccel 2.3.18 newly ship (cyrius 6.5.30 fixed the `distlib` bug
  that suppressed them), which makes the entry **redundant under cyrius ≥ 6.5.30 and
  measured byte-neutral — 857 136 B with or without it.** It is declared anyway as
  intent-documentation, and as insurance against a toolchain below 6.5.30 where
  sidecar auto-resolution disappears and the omission becomes a hard link failure.
  `sakshi` is pure-syscall (`clock_gettime`/`nanosleep`) — the no-libc rule holds
  (`readelf -d build/shu`: no dynamic section).

### Fixed

- **`shu-ai` is back in its pre-6.4.66 size band: ~15.49 MB → ~3.02 MB**
  (15 489 136 → 3 170 560 B), with static `.bss` falling **13 477 224 → 870 992 B
  (−93.5%)**. This closes the M4 item filed at 0.7.11, purely as a function of the
  toolchain pin — no dep or source change contributed.
- **The 0.7.11 root-cause diagnosis of that bloat was misattributed and is corrected
  here.** It was *not* "two oversized array locals in the sandhi/TLS chain." The
  driver was **sigil's banked crypto workspace held as module-level array globals**:
  6.4.66's `lib/sigil.cyr` declared ~1 587 782 top-level `var X[N]` elements
  (`_rsa_blind_prod[65536]`, the `_bn_*` bignum engine, `_pss_*` — each 512 B ×
  `SIGIL_CRYPTO_BANKS` = 64 lanes) ≈ 12.7 MB, i.e. **~94% of the measured `.bss`**.
  cyrius 6.5.22 folded sigil 3.12.9, which localised the RSA sign/blind/CRT workspace
  and the bignum engine to stack frames (upstream: *"9.53 MiB of .bss reclaimed"*).
  6.5.35's sigil declares 13 954 such elements. The two actual "oversized array
  local" notes — `sigil.cyr` `var SCR[352256]` (argon2 scratch) and `var buf[262144]`
  (hash-file I/O scratch), ~614 KB combined — were only ~4.5% of the old figure,
  which is exactly why they were the wrong suspect. **Those two notes still fire ×2
  on the `shu-ai` build and are expected, not a residual regression.**
- **Root `cyrius.cyml`'s `bayan` rationale corrected.** It claimed *"the bundle calls
  `bayan_json_get`"* — it does not. ai-hwaccel's dist contains zero `bayan_*`
  references (the only `json_*` tokens are four local variable names). `bayan` is
  still required, but as a **parse-time leaf** declared by the dist sidecars. Recorded
  so a future cut doesn't drop it for the stated-and-false reason — or keep it for one.

### Known — lean `shu` size regression under the 6.5.x codegen (backlog / M4)

- The lean monitor grew **495 512 → 857 136 B (+361 624 B, +73%)**, `.bss` **71 664 →
  145 000 B**. Isolated by building the *old* dep set under the *new* toolchain:

  | Build | Size | Delta |
  |---|---:|---|
  | 0.7.11 — 6.4.66 + old deps | 495 512 B | — |
  | 6.5.35 + **old** deps | 757 616 B | **+262 104 B — toolchain** |
  | 0.7.12 — 6.5.35 + new deps | 857 136 B | **+99 520 B — deps** |

  So ~72% of the growth is the compiler and ~28% the dep bumps (ai-hwaccel's bundle
  alone grew 179 098 → 209 216 B, plus `sakshi` newly in the lean closure). niyama's
  1.0.7 changelog bisects the compiler half to **6.5.15 → 6.5.16**: cycc now emits
  every manifest-included stdlib module rather than pruning to what `main` reaches,
  and `CYRIUS_DCE=1` NOPs dead functions in place instead of removing them, never
  dropping unreferenced data tables. Confirmed here — **`build/shu-dce` is 857 136 B,
  byte-for-byte identical to the non-DCE build** (DCE parity still passes; it just no
  longer shrinks anything). Against design-spec §8's `< 256 KB` target the lean
  monitor moves from ~1.9× to **~3.3× over**. This replaces the `shu-ai` entry as the
  M4 size item.

### Verified

- Lean `shu`: `cyrius build` clean, `tests/chakshu.tcyr` **57/57**, `scripts/smoke.sh`
  **PASS** (17 gates), `tests/integration_smoke.py` PTY suite **7/7 PASS**, DCE parity
  **PASS**. `shu -p` wall time **~112 ms**, unchanged. `shu --version` reports
  `chakshu 0.7.12`.
- `shu -p` renders the GPU line with **stderr exactly 0 bytes** — mihi 1.2.4's
  `SK_WARN` clamp confirmed working; no `detect: profiles=N` leak into the frame.
- AI `shu-ai`: `cyrius build` clean (`CYRIUS_ALLOW_PARENT_INCLUDES=1`),
  `tests/chakshu-ai.tcyr` **13/13**.
- `cyrius lint` over `src/*.cyr`: **0 non-cosmetic warnings** (the ci.yml gate).
- `tests/hoosh_stub_smoke.py` still cannot run on the dev box (sandhi resolves via
  `fdlopen`→libc `getaddrinfo`); the `--explain` fallback correctly printed the
  redacted context instead. Unchanged posture — CI marks that gate `continue-on-error`
  pending its first green on a libc runner.

### Process note

- Upstream now publishes a **`dist/*.deps` sidecar per bundle** naming the stdlib
  leaves that fold requires. On every future dep bump, union the sidecars and diff
  against `[deps].stdlib` — one command that would have caught this cut's `sakshi`
  question, and the earlier `json`→`bayan`, `unicode`, and `agnosys`→`sys` surprises.
- **`cyrius fmt` now rewrites files in place** as of 6.5.28 (`--check` is the
  non-destructive form). Nothing in `ci.yml`, `release.yml` or `scripts/` invokes it —
  do not add a bare `cyrius fmt` to CI.

## [0.7.11] — 2026-07-17 — Interim refresh: Cyrius 6.4.66 + mihi 1.2.1 + niyama 1.0.6

Toolchain/dependency refresh — no new feature surface at the chakshu CLI. Resolves
the manifest pin drift (both manifests pinned `6.2.37`; the installed wrapper is
`6.4.66`) and pulls every dependency to its current tag. Both builds compile clean
and pass; version reports `chakshu 0.7.11`.

### Changed

- **Cyrius toolchain pin `6.2.37` → `6.4.66`** — in **both** manifests (`cyrius.cyml`
  lean `shu`, `ai/cyrius.cyml` `shu-ai`). Spans the 6.3.x line and most of 6.4.x; no
  chakshu source changes were needed (all stdlib modules chakshu declares still
  resolve under 6.4.66).
- **mihi `1.1.3` → `1.2.1`** (both manifests) — latest tag. mihi 1.2.1 still pins
  ai-hwaccel `2.2.6` transitively, so chakshu's ai-hwaccel pin holds at `2.2.6`
  (ABI-consistency of the concatenated `dist/mihi.cyr` + `dist/ai-hwaccel.cyr`
  bundle). The identity/static API chakshu reads is unchanged.
- **darshana `0.8.0` → `0.9.0`** (`ai/cyrius.cyml` only) — brings the AI manifest in
  lockstep with the root manifest, which advanced to `0.9.0` at v0.7.10. No TTY
  surface change on Linux.
- **niyama `1.0.5` → `1.0.6`** (`ai/cyrius.cyml`) — latest tag (built for cyrius
  6.4.64, aligned with the 6.4.66 pin). re2 redaction API unchanged.
- **ai-hwaccel held at `2.2.6`** — deliberately *not* bumped to its latest (`2.3.14`);
  the pin tracks whatever mihi pins transitively (2.2.6), not ai-hwaccel's own latest.

### Verified

- Lean `shu`: `cyrius build` clean, `tests/chakshu.tcyr` **57/57**, `scripts/smoke.sh`
  **PASS** (17 gates, ~0.11 s wall). Binary shrank to **~0.48 MB** (495 512 B) under
  6.4.66 — down from ~0.90 MB.
- AI `shu-ai`: `cyrius build` clean (`CYRIUS_ALLOW_PARENT_INCLUDES=1`),
  `tests/chakshu-ai.tcyr` **13/13**.

### Known — `shu-ai` size regression under the 6.4.66 codegen (backlog / M4)

- The AI build grew from **~2.27 MB to ~15.49 MB** purely as a function of the
  toolchain pin. Isolated to the **compiler codegen**, not the dep bumps: the same
  dep set built under a `6.2.37` pin is 2.27 MB; under `6.4.66` it is 15.49 MB.
  The 6.4.66 compiler promotes two *oversized array locals* in the sandhi/TLS chain
  into shared `.bss` globals (build note: *"oversized array local kept in shared
  global (not per-thread) — exceeds per-fn stack budget; use alloc()"* ×2), producing
  a **13.48 MB static `.bss`** where 6.2.37 emitted ~360 KB. The linker places
  `.rodata` after that `.bss`, so the file physically extends to ~15 MB (not sparse).
  DCE cannot strip it (it NOPs unreachable *code*, keeps `.bss`); the only fix is
  upstream — the sandhi/TLS stdlib buffers moving to `alloc()`, or a cycc codegen
  change. The **lean `shu` is unaffected** (it pulls none of that chain, and actually
  shrank). Filed as an M4 / upstream-cyrius concern; the AI build remains the
  documented heavy opt-in.

## [0.7.10] — 2026-07-08

Unblocks the `--agnos` build (the `shu` entry in agnosticos' `build-dev.sh`
agnos-dev docker image). `cyrius build --agnos src/main.cyr shu` failed to link
on `undefined variable 'TTY_SIGMASK_EXIT'` — the first of several Linux-only
symbols in `tui_run`'s interactive input-mux.

### Changed

- **darshana `0.8.0` → `0.9.0`** (`cyrius.cyml`) — picks up the agnos signalfd
  branch (`tty_open_signalfd` / `tty_close_signalfd` + `TTY_SIGMASK_EXIT` /
  `TTY_SIGMASK_WINCH`), which resolves those symbols on agnos. TTY surface
  unchanged on Linux.

### Fixed

- **`--agnos` build** — gated `tui_run`'s epoll/signalfd interactive input-mux
  behind `#ifndef CYRIUS_TARGET_AGNOS` (`src/tui.cyr`). The block is Linux-only
  in shape — the cyrius stdlib epoll surface it uses (`EPOLLIN` /
  `EPOLL_CTL_ADD` / `epoll_event_new` + 4-arg `sys_epoll_ctl` / `sys_epoll_wait`)
  is absent / differently-shaped on agnos, and mirshi's epoll carries no per-fd
  `data` tag this loop dispatches on. It is also **unreachable** on agnos:
  darshana's `tty_raw` returns `-1` there, so `tui_run` bails to the
  not-a-TTY message before the block. Interactive `shu` degrades to the `-p`
  plain-snapshot path on agnos; the Linux TUI is byte-identical. Verified:
  `--agnos` build succeeds and `shu` / `shu -p` run under mirshi (Linux path
  unchanged).

## [0.7.9] — 2026-06-22

### Changed

- **Dropped `agnosys`; rewired the mihi probe chain onto the native `sys` stdlib module.**
  cyrius retired the stale stdlib `agnosys` snapshot at **6.2.37**. chakshu pulled it only
  transitively (via mihi's `agnosys_uname`), so this drops `"agnosys"` from the stdlib list in
  **both** manifests (lean `shu` + `ai/` `shu-ai`), adds `"sys"`, and bumps **mihi `1.1.1` →
  `1.1.3`** (the mihi half of the rewire → `sys_uname` / `sys_sysinfo`). Brought the `ai/`
  manifest current too (darshana `0.7.1` → `0.8.0`, cyrius `6.2.36` → `6.2.37`), and added a
  `cyrius lib sync` CI step on both build paths for the opt-in-vendored `sys` module (`lib/` is
  gitignored / CI-regenerated). **Host build verified clean; no monitor-surface change.** The
  planned `--watch` / `--with-logs` M3 cut slides to **v0.7.10**.

### Known — AGNOS build gap (backlog)

- With agnosys cleared, the `--agnos` build now reaches its **next** blocker: chakshu's TUI
  render loop is built on the Linux **signalfd + epoll** model (SIGWINCH resize + signal
  multiplexing via darshana's `TTY_SIGMASK_*` / `tty_open_signalfd`, all Linux-only — 18
  signal-path refs, no agnos gating). Agnos-native `shu` is its own arc (agnos-native
  resize/signal handling), tracked in `docs/development/roadmap.md`. The lean `shu` runs on
  Linux today; AGNOS support lands post-this-cut.

## [0.7.8] — 2026-06-22

### Changed

- **cyrius toolchain pin `6.2.24` → `6.2.36`** — in **both** manifests: top-level `cyrius.cyml`
  (lean `shu`) **and** `ai/cyrius.cyml` (`shu-ai`). Aligns with the latest cyrius. Both builds
  re-verified clean (shu-ai via the CI's `CYRIUS_ALLOW_PARENT_INCLUDES=1`); the `--agnos` build
  remains blocked **upstream** on the cyrius-stdlib
  `agnosys` Landlock gap (filed:
  `cyrius/docs/development/issues/2026-06-22-agnosys-stdlib-security-fns-not-agnos-gated.md`),
  not on this pin. (The planned `--watch` / `--with-logs` M3 cut slides to **v0.7.9**.)

## [0.7.7] — 2026-06-22 — Interim refresh: darshana 0.8.0 (agnos winsize#60)

Dependency refresh. No new feature surface at the chakshu CLI. (The M3-closing
`--watch` / `--with-logs` cut that 0.7.6 earmarked for v0.7.7 shifts to **v0.7.8** —
this slot is taken by the darshana refresh, mirroring 0.7.6's interim-refresh pattern.)

### Changed

- **`[deps.darshana]` 0.7.1 → 0.8.0** — darshana's minor cut adds the agnos
  `tty_winsize` branch backed by the kernel `winsize`#60 syscall (agnos 1.45.13). On
  Linux the TTY surface chakshu consumes is unchanged (host build clean); on agnos
  `tty_winsize` now **resolves** (it was Linux-only, so an agnos build couldn't link
  it), letting `_tui_update_winsize` read the real framebuffer console grid instead
  of the 24×80 fallback. This benefit is **latent**: chakshu's agnos build is still
  blocked upstream of winsize by the `agnosys` → `agnodrm` migration (the agnos target
  fails on `agnosys`'s Landlock syscalls — unrelated to this dep bump). Host build
  verified; agnos build deferred to the agnosys-migration arc.

## [0.7.6] — 2026-06-19 — Interim refresh: Cyrius 6.2.24 + mihi 1.1.1 + darshana 0.7.1

Toolchain/dependency refresh. No new feature surface at the chakshu CLI —
the M3-closing `--watch` / `--with-logs` cut moves to **v0.7.7**.

### Changed

- **Cyrius toolchain pin** `6.2.2` → `6.2.24` (both manifests), aligning
  with the installed wrapper (6.2.25). Both builds compile clean — lean
  `shu` (57 tests) and `shu-ai` (13 tests) green, smoke gate PASS. No
  source changes were required for the 6.2.x line.
- **mihi** `1.0.0` → `1.1.1` (both builds) — latest tag (built for cyrius
  6.2.22). The identity/static API chakshu reads (hostname / kernel /
  distro / cpu_model / cpu_count / mem_* / uptime / gpu_*) is unchanged.
- **darshana** `0.7.0` → `0.7.1` (both builds) — latest tag (built for
  cyrius 6.2.22). Patch-level refresh; the TTY/raw-mode surface chakshu
  consumes is unchanged.

### Held

- **ai-hwaccel** stays at **2.2.6** — pin tracks mihi 1.1.1's own
  transitive pin to keep the concatenated `dist/mihi.cyr` +
  `dist/ai-hwaccel.cyr` bundle ABI-consistent. 2.3.x tags exist (up to
  2.3.12); adopting them is deferred to a coordinated mihi bump.
- **niyama** stays at **1.0.5** (AI build) — already the latest tag.

## [0.7.5] — 2026-06-13 — Interim refresh: Cyrius 6.2.2 + niyama 1.0.5

Toolchain/dependency refresh. No new feature surface at the chakshu CLI —
the M3-closing `--watch` / `--with-logs` cut moves to **v0.7.6**.

### Changed

- **Cyrius toolchain pin** `6.1.29` → `6.2.2` (both manifests). The
  installed wrapper had already advanced to 6.2.2; this aligns the pins
  with it. Both builds compile clean on 6.2.2 — lean `shu` (57 tests) and
  `shu-ai` (13 tests) green, smoke gate PASS. No source changes were
  required for the 6.1.x → 6.2.x line (the `json`→`bayan` rename and
  directory-style stdlib modules from 6.1.x still apply).
- **niyama** `1.0.4` → `1.0.5` (AI build only) — re2 redaction engine,
  latest tag. Redaction tests unchanged and green.
- Help text + `src/ai.cyr` header: the planned-cut labels for `--watch` /
  `--with-logs` now read **(0.7.6)** (were 0.7.4 — those features have not
  shipped yet; this tracks the renumbered feature cut).

### Held

- **ai-hwaccel** stays at **2.2.6** — pin tracks mihi 1.0.0's own
  transitive pin to keep the concatenated `dist/mihi.cyr` +
  `dist/ai-hwaccel.cyr` bundle ABI-consistent. 2.3.x tags exist; adopting
  them is deferred to a coordinated mihi bump (roadmap M4).
- **darshana** `0.7.0` and **mihi** `1.0.0` are already at their latest
  tags — no change.

## [0.7.4] — 2026-06-10 — M3 live transport II: hoosh 2.3.5 auth + SSE streaming + `--explain` smoke

### Added

- **SSE streaming in the `?` overlay.** The TUI explain overlay now streams
  hoosh's answer incrementally (`ai_hoosh_stream` → `sandhi_http_stream`
  with `"stream":true`): sandhi parses the SSE, and `_ai_stream_cb` extracts
  each OpenAI `delta.content` (reusing `_ai_extract_content`) and renders it
  as it arrives. **Esc / q cancels mid-stream** (non-blocking `poll(stdin)`
  in the callback returns 0). Falls back to the redacted-context preview if
  nothing streams. `--explain` (CLI one-shot) stays request→render. Replaces
  the 0.7.3 blocking placeholder. Happy-path needs a live hoosh + real TTY
  to verify visually.

### Changed

- **hoosh 2.3.5 compatibility — bearer-token auth.** hoosh now enforces
  `Authorization: Bearer <token>` on `/v1/*` when tokens are configured (a
  token-less gateway still "allows all", so unauthenticated calls keep
  working against it). `--explain` and the `?` overlay now send the header
  when `$CHAKSHU_HOOSH_TOKEN` is set, and omit it otherwise — compatible
  with both modes. New `_ai_hoosh_headers` builds Content-Type + optional
  auth, reused by the (upcoming) SSE stream path. Endpoint / port / request
  / response are unchanged from 0.7.3 (`POST /v1/chat/completions`, `:8088`,
  OpenAI format, `"content"` extraction).

### Pending

- `--explain` smoke gate (needs a live or stubbed hoosh in CI).
- Live-hoosh verification pass: confirm the real served model name
  (`$CHAKSHU_MODEL`, default "default") and the streamed `?` overlay visually.

## [0.7.3] — 2026-06-10 — M3 live transport: lean/AI split + hoosh `--explain` + `?` overlay

### Added

- **Live `--explain` via hoosh** (`src/ai.cyr`): builds an OpenAI chat
  request, POSTs to the hoosh gateway (`POST /v1/chat/completions`,
  default `:8088`, overridable via `$CHAKSHU_HOOSH_URL` / `$CHAKSHU_MODEL`)
  using sandhi's HTTP client, extracts the answer, and prints it. Any
  failure (unreachable / non-200 / no content) degrades to the redacted-
  context preview. JSON escape + content extraction unit-tested. The live
  POST needs a running hoosh to verify; design-spec §6.3's "Unix socket /
  daimon.sock" framing was stale — the real path is hoosh's HTTP API.
- **TUI `?` explain overlay** (`ai_tui_explain`): in `shu-ai`, `?` takes
  over the screen, shows an "asking hoosh" line, makes the call, and renders
  the answer (or the redacted-context fallback) until a key is pressed; in
  lean `shu` it shows a "run shu-ai" notice. The prompt-building is shared
  with `--explain` via `_ai_prompt_for_pid`. Request→render for now;
  incremental SSE streaming (`sandhi_http_stream` + Esc-cancel) is a
  follow-up refinement. Needs a live hoosh + real TTY to verify visually.

### Changed — **lean / AI binary split**

- **`shu` is now monitor-only (~0.86 MB)** — no AI deps. The AI build
  `shu-ai` (~2.57 MB) lives in `ai/` as a sub-project that shares the
  monitor source (`../src/*`, via `CYRIUS_ALLOW_PARENT_INCLUDES=1`) and
  adds `src/ai.cyr` + the sandhi/niyama dep chain. Rationale: AI deps are
  force-linked by the toolchain (DCE NOPs but keeps bytes), so the only way
  to keep the default monitor small is to keep those deps out of its
  manifest. Lean `shu` is now smaller than btop's install and beats htop
  once their shared libs (ncurses/libc/libstdc++) are counted.
- **CLI extracted to `src/cli.cyr`** (shared `chakshu_main()`); `src/main.cyr`
  (lean) includes `src/ai_stub.cyr`, `ai/main.cyr` includes `src/ai.cyr`.
  `--explain` / `?` in the lean build point users at `shu-ai`.
- **Tests split**: `tests/chakshu.tcyr` (monitor parsers, 57) +
  `ai/tests/chakshu-ai.tcyr` (redaction / prompt / JSON, 13).
- **CI** builds + tests both binaries; version check now reads
  `CHAKSHU_VERSION` from `src/cli.cyr`.
- **Toolchain pin** `6.1.28` → `6.1.29`.

## [0.7.2] — 2026-06-10 — M3 foundation: `--explain` context + niyama redaction

**Minor — first AI-integration surface (M3 foundation).** `--explain
<PID>` and the TUI `?` key are wired; the live daimon transport +
streamed answer land at 0.7.3, `--watch` / `--with-logs` at 0.7.4.

### Added

- **`src/ai.cyr`** — AI-integration module:
  - **`ai_redact_cmdline`** — design-spec §6.2 secret redaction, driven
    by niyama's re2 engine. Tokenizes the printable cmdline; for any
    `key=value` whose key matches `password|token|secret|key|passwd`
    (case-insensitive on the lead letter and on KEY), the value is
    replaced with `***`. Fail-safe: if the detector regex can't compile,
    `key=value` values are redacted rather than leaked.
  - **`ai_build_prompt`** — assembles the explain prompt from facts the
    user can already see (process identity/state/rss, redacted command,
    one-line system summary). Pure formatter; privacy by construction —
    no env vars, no /home, no untrimmed args (design-spec §6.2).
  - **`ai_explain`** — `--explain <PID>` one-shot: gathers /proc facts,
    redacts, assembles, and prints the **redacted context that will be
    sent** to daimon, then reports transport status. Makes the prompt
    auditable now ("AI is opt-in and visible", design-spec §2.2/§6).
- **`--explain <PID>`** wired in `src/main.cyr` (was a placeholder).
- **TUI `?` key** — captures the selected row's pid and shows a transient
  hint pointing at `shu --explain <pid>`; `[?] explain` added to the
  status-line hints. The streamed overlay replaces the hint at 0.7.3.
- **Tests** — 8 new assertions (65 total): exact-output redaction cases
  (privacy-critical) + prompt-assembly shape.

### Changed

- **`cyrius.cyml [package].cyrius`** — `6.1.27` → `6.1.28`. 6.1.28's dep
  resolver handles **directory-style stdlib modules**, which 6.1.27 could
  not — required to pull `unicode` (see below). No source change.
- **`cyrius.cyml [deps]`** — added **niyama `1.0.4`** (re2 redaction; first
  niyama tag built on 6.1.27+) and the **`unicode`** stdlib module (niyama's
  re2/fuzzy engines reference `unicode_category` / `unicode_to_lower` / the
  `NFD`/`NFC` normalization constants). ai-hwaccel stays 2.2.6, mihi 1.0.0,
  darshana 0.7.0.
- **`cyrius.lock`** — regenerated (now includes niyama + the `unicode`
  directory module).
- **`VERSION` / `CHAKSHU_VERSION`** — `0.7.1` → `0.7.2`.

### Notes

- **Binary size jumped to ~1.38 MB** (text 1 182 614 + bss 264 536),
  **over the relaxed `< 1 MB` M4 budget**. niyama's re2 hard-references the
  `unicode` data tables (~350 KB) plus niyama's own bundle (~248 KB), even
  though chakshu uses only re2 on ASCII patterns. This is the size/justifi-
  cation tension CLAUDE.md flags ("no external deps until justified"); see
  the M4 carry-forward in `docs/development/state.md`. Options on the table:
  pursue real DCE/`--strip-dead` of the unused niyama engines + unicode
  tables, or revert to a chakshu-local redactor.
- **`unicode` is a directory-style stdlib module** (`lib/unicode/*.cyr`).
  Pulling it requires the 6.1.28 resolver; 6.1.27 errored with
  `cannot read ./lib/unicode.cyr`.

## [0.7.1] — 2026-06-10 — toolchain + mihi v1.0 dep refresh

**Patch — toolchain bump and ecosystem-current dep refresh.** No
behavior change at the chakshu surface; the mihi API chakshu reads
and the darshana TTY surface it calls are both unchanged.

### Changed

- **`cyrius.cyml [package].cyrius`** — `6.0.1` → `6.1.27`. Aligns the
  manifest pin with the host wrapper (which had drifted ahead to
  6.1.27). No source changes required by the toolchain rev.
- **`cyrius.cyml [deps.mihi].tag`** — `0.8.0` → `1.0.0`. mihi's v1.0
  ship, unblocked once chakshu (mihi's gating consumer, M6) integrated
  at v0.6.0. The bundled identity surface chakshu reads
  (hostname / kernel / distro / cpu_model / cpu_count / mem_total /
  mem_free / uptime / gpu_*) is unchanged from 0.8.0 — same bytes,
  stable tag.
- **`cyrius.cyml [deps.ai-hwaccel].tag`** — held at `2.2.6`. The
  transitive pin tracks mihi's own `[deps.ai-hwaccel]` tag (mihi 1.0.0
  still pins 2.2.6), not ai-hwaccel's latest (2.3.x), to keep the
  concatenated `dist/mihi.cyr` + `dist/ai-hwaccel.cyr` bundle
  ABI-consistent. Comment block expanded to record the invariant.
- **`cyrius.cyml [deps].stdlib`** — `json` → `bayan`. The stdlib JSON
  module was renamed in the 6.1.x toolchain line: 6.0.x shipped
  `lib/json.cyr`; 6.1.27 ships `lib/bayan.cyr` (the `bayan_json_*` /
  `bayan_csv_*` / `bayan_cyml_*` families). Required by the toolchain
  bump — see Fixed.
- **`cyrius.lock`** — regenerated by `cyrius deps` against 6.1.27
  (34 → 44 locked deps; the prior lock was resolved through a stale
  `lib/` shadow).
- **`CHAKSHU_VERSION`** — `"chakshu 0.7.0"` → `"chakshu 0.7.1"` in
  `src/main.cyr` line 20.
- **`VERSION`** — `0.7.0` → `0.7.1`.

### Fixed

- **CI `cyrius deps` failure on 6.1.27** — `cannot read
  .../versions/6.1.27/lib/json.cyr`. The toolchain bump renamed the
  stdlib JSON module `json` → `bayan`; the manifest still requested
  `json`, which resolves on a 6.0.x dev box (and was further masked
  by a stale, gitignored `lib/json.cyr` shadowing the version-pinned
  toolchain lib) but fails on CI's clean checkout. Switched the dep to
  `bayan`; this also resolves the local `undefined function
  'bayan_json_get'` build warning, since the ai-hwaccel bundle calls
  the new `bayan_json_*` API that only `bayan.cyr` provides. Verified
  by wiping `lib/` and re-resolving to reproduce the CI clean state.

### Note

- **darshana** stays at `0.7.0` — already the ecosystem-current tag at
  this cut; no bump needed.
- **Binary size** grew to ~861 KB (882 120 B) at this cut — the real
  `bayan.cyr` is a fuller module than the old `json.cyr` (+~80 KB
  `.bss`/text). Still ~3.4× over the design-spec §8 `<256 KB` target;
  **deferred to M4** per the size-pressure carry-forward (the gap is a
  known DCE/`.bss`-stripping limitation, not new debt).

## [0.7.0] — 2026-06-06 (cycle-open: AGNOS as a build target)

### Added

- **AGNOS platform support — cycle opened** (VERSION → 0.7.0). An AGNOS-target build so the `shu` monitor runs on AGNOS: system stats via mihi's `uname`#34 / `sysinfo`#35 reads, and a kernel-log view via the new `klog`#36 syscall (reads the unified klug ring). Filtering stays the **agnsh `grep` builtin** — chakshu does NOT bundle its own grep. Inline; no platform-abstraction layer yet.

## [0.6.1] — 2026-05-20 — darshana 0.4.1 dep refresh

**Patch — forward-compat dep bump closing darshana's M4 milestone.**
chakshu's M2 (Full TUI) shipped at 0.5.0 on darshana 0.3.0, which
already satisfied the literal M4 gate ("chakshu M2 closes ... using
darshana"). This cut advances chakshu's darshana pin from 0.3.0 →
0.4.1 so darshana's M4 close ceremony aligns chakshu with the
ecosystem-current dep. **No behavior change** at the chakshu surface
— the v0.3.5/0.4.x darshana additions (SGR helpers, `tty_sgr` bounds
check, ADR 0002 state-restore posture) aren't called from chakshu;
its colour rendering stays in `src/tui.cyr`'s own 16-colour theme
path, and its exit/teardown wiring already conforms to ADR 0002.

The darshana surface chakshu *does* use is unchanged from 0.3.0:
`tty_raw` / `tty_cooked`, `tty_alt_enter` / `tty_alt_leave`,
`tty_clear` / `tty_clear_to_eol` / `tty_clear_to_end`,
`tty_cursor_hide` / `tty_cursor_show` / `tty_cursor_home`,
`tty_move`, `tty_winsize`, `tty_open_signalfd` + the
`TTY_SIGMASK_EXIT` / `TTY_SIGMASK_WINCH` constants. All names + ABIs
preserved.

### Changed

- **`cyrius.cyml [deps.darshana].tag`** — `0.3.0` → `0.4.1`. Comment
  block expanded to record the bumped surface (SGR helpers, bounds
  check, ADR 0002) and the rationale (forward-compat refresh, no
  chakshu callsites yet).
- **`cyrius.lock`** — auto-refreshed by `cyrius deps`.
- **`CHAKSHU_VERSION`** — `"chakshu 0.6.0"` → `"chakshu 0.6.1"` in
  `src/main.cyr` line 20.
- **`VERSION`** — `0.6.0` → `0.6.1`.

### Fixed

- **`cyrius.cyml [build].test`** — added `test = "tests/chakshu.tcyr"`.
  The manifest previously omitted the `test` key, so bare
  `cyrius test` had no entry point. Surfaced while verifying this
  bump (`cyrius test src/test.cyr` ran against a nonexistent path
  and exited non-zero without printing assertions); the actual unit
  suite lives at `tests/chakshu.tcyr` and stays at 57/57 green.

### Unchanged (deliberately)

- All chakshu source files — no functional edits beyond the version
  literal in `src/main.cyr`.
- mihi pin (`0.8.0`) and ai-hwaccel pin (`2.2.6`) stay put — M2.5's
  dep tree is current as of yesterday's 0.6.0 cut.
- Cyrius toolchain pin (`6.0.1`) — chakshu is already on the
  ecosystem-current cycc.

### Verification

- `cyrius build src/main.cyr build/shu` — OK on the bumped manifest.
- `cyrius test` (resolves to `tests/chakshu.tcyr` via the
  newly-added manifest key) — 57/57 passed.
- `bash scripts/smoke.sh` — all M0–M2.5 smoke gates green against
  the darshana 0.4.1 dist bundle.

## [0.6.0] — 2026-05-20 — M2.5 close (mihi integration)

**Milestone close.** chakshu now consumes the
[mihi](https://github.com/MacCracken/mihi) probe library for all
identity / static-fact reads (hostname, kernel, distro, CPU model,
core count, total/available memory, uptime, GPU/accelerators).
Per-frame deltas (CPU%, disk rate, network rate, per-pid stats)
stay chakshu-local. This cut unblocks **mihi v1.0** — mihi's M6 gate
was chakshu integration, and it's now closed.

**Layered architecture established**: chakshu owns the per-frame
delta loop + TUI + process management; mihi owns the identity probes.
Future identity additions (username resolution, swap reporting,
threads/FDs in focus mode) will accrete on the mihi side rather than
re-introducing hand-rolled `/proc` reads in chakshu.

### Added

- **`[deps.mihi]` (0.8.0) + `[deps.ai-hwaccel]` (2.2.6)** in
  `cyrius.cyml`. mihi 0.8.0 is an "acknowledgment cut" — `dist/mihi.cyr`
  is byte-identical to 0.7.0 (mihi's CHANGELOG: "M5 acknowledgment cut.
  No source changes"). chakshu's surface against mihi is identical to
  what iam (mihi-0.7.0) consumes; bumping to 0.8.0 keeps chakshu's
  pin tracking mihi's latest tag.
- **Cyrius toolchain pin bumped 5.10.20 → 6.0.1** to match mihi's
  pin and the host's de-facto toolchain. Silences the M2-era
  toolchain-drift warning.
- **New stdlib modules** in the dep envelope: `slice`, `agnosys`,
  `fnptr`, `thread`, `freelist`, `ct`, `json`, `bench`. All
  transitively referenced by mihi and ai-hwaccel's distlib bundles;
  DCE eliminates the unused code from the linked binary.

- **`-p` plain-snapshot output now surfaces the full identity block:**
  ```
  host: <hostname>  up: <Nd HH:MM>  load: <L1 L5 L15>
  kern: Linux <release>  distro: <PRETTY_NAME>
  proc: <CPU model> (<N> cores)
  gpu:  <accelerator name> (<MiB>)               (omitted if none)
  mem:  <used> MiB used / <total> MiB total
  cpu:  <pct>%  disk: rd ... wr ...  net: rx ... tx ...
     PID S  CPU%  MEM% CMD
     ...
  ```
  - `proc:` (not `cpu:`) is the new label for the CPU-model line so it
    doesn't collide with the existing `cpu:` delta line — plain-mode
    output is sacred per design-spec §2.2.
  - `gpu:` line is **omitted entirely** when `mihi_gpu_count() == 0`
    (most CI runners + cloud VMs).
  - On hosts with multiple accelerators, the `gpu:` line lists them
    comma-separated.

- **GPU panel in TUI table mode** — chakshu's first GPU surface
  inside the interactive view. Sits at row 3, between `mem:` and the
  CPU/disk/net delta line. The row slot is reserved unconditionally
  so plug/unplug at runtime doesn't shift the process table — re-renders
  stay layout-stable.

- **Identity reads in TUI focus mode (`--pid N`)** also route
  through mihi (hostname, uptime, mem_total for the focused-pid mem%
  calc). No layout change; same row positions as v0.4.0.

### Changed

- **TUI table-mode layout shifted down by 1 row** to accommodate the
  GPU panel slot. Process-table viewport is now `_tui_rows - 6`
  (was `_tui_rows - 5`). Re-renders, SIGWINCH, sort/filter/kill,
  arrow-nav — all updated and PTY-smoke green.
- **`mihi_mem_free` actually reads `MemAvailable`** (per the mihi
  probe's own docstring) — preserves chakshu's pre-M2.5 "used =
  total - available" semantic, not the misleading "used = total -
  truly-free" semantic. No user-visible regression. The pre-3.14
  MemAvailable-absent → MemFree fallback that lived in
  `snapshot.cyr` is dropped; AGNOS targets current kernels and mihi
  is the layer that would re-add the fallback if needed.

- **`scripts/smoke.sh` updated for the new header shape.** Header
  assertions switched from absolute-line-number to line-anchored
  `grep` patterns (gpu line is host-variable, so line numbers no
  longer stable). Process-row counts now derived as "rows after the
  PID header" rather than total line counts. New co-field
  assertions: `distro:`, `(N cores)`.

- **`docs/design-spec.md` §3 (Data Sources)** restructured into
  identity-via-mihi and deltas-via-`/proc` layers. §4 (TUI Layout)
  mock now matches shipped text-anchored layout (the v0.1-scaffold
  box-drawn mock with CPU/Mem bar graphs is gone — bars are an M4
  polish target).

### Performance / size

- `shu -p` wall time unchanged from v0.5.0 (~110-111 ms, dominated
  by the 100 ms inherent two-sample window).
- **Binary size grew 292 KB → ~772 KB DCE'd** (text 588 KB + bss
  201 KB + data 0). The +458 KB text growth is mihi + ai-hwaccel —
  ai-hwaccel ships the full GPU/NPU/TPU/AI-ASIC detection-backend
  stack (ROCm, Intel NPU, AMD XDNA, Qualcomm, Groq, Samsung NPU,
  MediaTek APU), all linked in even though chakshu uses only the
  `registry_detect_no_exec()` entry. Cyrius DCE NOPs unreachable
  fns (~379 KB NOPed this cut) but doesn't strip them from the binary;
  M4 polish/perf needs to either pressure upstream codegen or pursue
  the `alloc()`-restructure path that the build hint flags. The
  design-spec §8 `<256 KB` target is now ~3× over — renegotiate or
  pursue stripping; flagged as M4 carry-forward.

### Known issues / carry-forward

- Identity panel placement in the TUI (kern / proc / distro lines) is
  M4 polish — the table view omits these to keep the process table
  tall; only `gpu:` made it into the table view at M2.5.
- USER column, swap reporting, username resolution still M2-deferred
  per `roadmap.md`.

## [0.5.0] — 2026-05-19 — M2 close

**Milestone close.** The full interactive TUI is shipped: alt-screen
mode, signal-safe cleanup, 1Hz refresh, SIGWINCH-driven re-layout,
arrow/sort/filter/kill keybinds, color theme, `--pid` focus mode, and
PTY-driven integration smoke. chakshu now functions as a usable
`htop` / `btop` replacement; AGNOS Bazaar default switch follows in
the M2.5 mihi-integration release.

This is a summary cut — no new code lands in 0.5.0 beyond the
M2 close audit. The substantive M2 work shipped across v0.2.1
through v0.4.0; see those entries for details.

### M2 arc summary (v0.2.1 → v0.4.0)

| Cut | Slice | Headline |
|-----|-------|----------|
| v0.2.1 | A+B+C | Alt-screen + raw mode + signalfd cleanup + 1Hz refresh loop |
| v0.2.2 | D+E   | SIGWINCH + dynamic window size + ↑↓ select + `s` sort cycle + viewport scrolling; 3 QA bugs fixed |
| v0.2.3 | E.5   | Filter mode + status line; cmdline-fall-through fix |
| v0.2.4 | F     | `k` kill + confirm dialog → SIGTERM |
| v0.2.5 | G.1   | PTY integration smoke gate; 2 latent input/winsize bugs caught + fixed |
| v0.3.0 | G.2   | 16-color theme + `--color` flag |
| v0.4.0 | G.3   | `--pid N` focus mode + render dispatcher + PTY smoke #7 |

### G.4 — close audit findings

- **Privacy invariants intact.** Zero reads of `/home`, env vars, or
  command-line args as prompt material. Surface to be exercised again
  at M3 (AI integration) when redaction lands.
- **No FFI / libc / dlopen** anywhere in `src/` — only comments
  asserting their absence. Stdlib + darshana 0.3.0 envelope holds.
- **Signal cleanup exhaustive.** Single `_tui_teardown` call site
  at `tui.cyr:1166`; all loop-exit paths (q, Ctrl-C, external
  HUP/INT/TERM via signalfd, degraded epoll-failed fallback) fall
  through to it before fd close. Signalfd-based design avoids the
  x86_64 `sa_restorer` trampoline trap entirely.
- **Stack footprint safe.** Largest single-fn stack accumulation is
  `tui_render_focus_frame` at **29 922 bytes** (~47% margin under
  the 64 KiB threshold).
- **Performance unchanged from v0.3.0 baseline.** `shu --version`
  cold start ~1 ms (design-spec §8 target <5 ms ✓). `shu -p` wall
  ~110-111 ms (≈100 ms inherent two-sample window + ~10 ms work —
  the work portion meets the <30 ms target with 3× margin). Steady-
  state CPU and memory-resident measurement deferred to M4 polish
  (host has no GNU `time`; needs proper tooling pass).
- **Binary size grew 183 KB → 293 KB across the M2 arc.** Investigation
  pinned the bulk to toolchain codegen drift (Cyrius 5.10.20 → 6.0.1,
  used de-facto despite the pin), not chakshu source. Of 165 KB bss:
  ~8.3 KB is chakshu module-globals + darshana 60 bytes; the
  remaining ~161 KB is Cyrius-runtime-emitted statics outside source
  control. Carry-forward for M4 — the design-spec §8 `<256 KB` DCE
  target is now ~37 KB over and may need either codegen pressure on
  the Cyrius project or implementing the build hint's
  `alloc()`-for-large-buffers restructure. Worth surfacing at
  agnosticos genesis level if other first-party binaries see the
  same 5.10 → 6.0 footprint jump.

### Changed

- Help text footer at `src/main.cyr:53` updated from
  `Status: v0.1.0 scaffold. Most flags are placeholders pending
  M1-M3.` to a current M2-complete / M3-ahead line.

### Known deferrals carried into M2.5+ (for the record)

These items showed up in the design-spec walk but were intentionally
not addressed at M2 close; logged here so they don't get re-discovered:

- **CPU/Mem bar graphs** (design-spec §4). Spec mocks
  `[████░░░░] 23%`; chakshu emits text-only. Decision deferred to M4
  polish — either update the spec or implement bars.
- **§9 spec language about "panic paths" and "double-fault path
  resets termios via direct syscall before re-raising"** is
  scaffold-era aspirational language that doesn't match Cyrius
  reality. Shipped behavior (signalfd-driven clean teardown) covers
  the realistic failure modes. Spec patch is a paragraph; deferred
  to a documentation sweep.
- **USER column, swap reporting, username resolution, threads/FDs in
  focus mode** — already enumerated as M2-deferred in `roadmap.md`.
- **Design-spec header still reads `Status: Scaffold (2026-05-07)`** —
  stale at M2 close; touched in this cut to read `M2 complete`.

## [0.4.0] — 2026-05-19 — `--pid` focus mode

Slice G.3 lands: `shu --pid N` launches the TUI focused on a single
process. The last code-bearing slice before the M2-close audit (G.4
cuts as v0.5.0). QA-confirmed before tag.

### Added

- **M2 Slice G.3 — `--pid N` focus mode.** New CLI flag launches
  the TUI focused on a single process. Layout (4 rows + status):
  - Row 1: `host: ...  up: ...  load: ...` (same as table mode)
  - Row 2: `── PID <N> (<comm>) <state> ──` (state colored)
  - Row 3: `ppid: X  uid: X  threads: X  rss: X KiB  mem: X%`
  - Row 4: `cmdline: <full cmdline, clipped to terminal width>`
  - Status row: `[k] kill  [q] quit  (focus mode — single process)`

  Refresh tick still applies (1Hz default). If the focused process
  exits during refresh, rows 2-4 collapse to `PID N has exited.`
  in red and the status row updates to `[q] quit (focused process
  exited)` — user can see the death and quit cleanly.

  `--pid` validates the PID exists at startup by attempting to open
  `/proc/<N>/stat`; failure exits 1 with `chakshu: --pid N: no such
  process`. `--pid 0` and missing-value get EXIT_USAGE.

- **Render dispatcher.** `tui_render_frame` is now a 5-line
  dispatcher that picks `tui_render_table_frame` (existing, renamed)
  or `tui_render_focus_frame` (new) based on `_tui_focus_pid`. All
  call sites unchanged — refresh tick / SIGWINCH / key events still
  call `tui_render_frame`.

- **Focus-mode key handling.** Sort/filter/arrow keys are no-ops
  in focus mode (no selection, no sortable list). `k` kills the
  focused pid (rather than the selected row); confirm flow shared
  with table mode. q/Ctrl-C exit; signalfd cleanup unaffected.

- **PTY smoke test #7** — exercises `shu --pid 1 → q`, asserts
  `PID 1` header + `cmdline:` label + `focus mode` status hint
  are present in output.

## [0.3.0] — 2026-05-10 — color theme

First minor bump of the M2 cycle — the TUI is now colored. Header
labels are bold; CPU%/MEM% values band on green/yellow/red
thresholds; process state letters color-code by category. Plain
mode (`-p`) stays uncolored per the deterministic-bytes rule.
QA-confirmed before tag.

### Added

- **M2 Slice G.2 — color theme + `--color` flag.** TUI mode now
  emits a 16-color theme by default. Plain mode (`-p`) is unaffected
  (deterministic bytes per design-spec §2.2).
  - **Header labels bolded:** `host:`, `up:`, `load:`, `mem:`,
    `cpu:`, `disk:`, `net:`, `wr`, `tx`, `rx`.
  - **CPU% column band:** green `< 25%`, yellow `< 70%`, red `>= 70%`.
  - **MEM% column band:** green `< 50%`, yellow `< 80%`, red `>= 80%`.
  - **State letter color:** R=green (running), D=blue (uninterruptible),
    Z=red (zombie), T=yellow (stopped), I=cyan (kernel idle —
    distinct semantic from S since these are kworker/* threads),
    others (S sleeping, etc.) dim.
  - **PID column dimmed** for visual hierarchy.
  - **Selection bar interaction:** colors are suppressed inside the
    reverse-video highlight so the bar stays visually clean (red-on-
    reversed-row would be illegible noise).
- **`--color {auto, always, never}` CLI flag.** Default `auto`; `auto`
  and `always` both enable color in TUI mode (true `auto` with `$TERM`
  detection is M3 polish — currently they're identical). `never`
  disables all color escapes. Validation rejects unknown values
  with EXIT_USAGE + helpful stderr message.
- New tui.cyr globals: `_tui_color_enabled`, `_tui_color_suppress`.
- New helpers: `_tui_color_emit/red/green/yellow/blue/cyan/dim/bold/reset`,
  `_tui_color_pct_band(pct, low, mid)`, `_tui_color_state(byte)`.
  Inline in tui.cyr; promotion to darshana deferred until cyim asks.

## [0.2.5] — 2026-05-10 — PTY smoke + input fixes

A patch release shipping Slice G.1: a PTY-based integration smoke
that drives the TUI through real keystrokes under a real terminal.
The new test caught two latent bugs immediately on its first run —
both shipping fixed in this release.

### Added

- **M2 Slice G.1 — PTY integration smoke gate.** New
  `tests/integration_smoke.py` spawns chakshu under a real PTY (so
  `tty_raw` succeeds), drives recorded keystroke sequences, and
  asserts on output substrings + exit code. Six test cases cover
  Slices A-F end-to-end:
  - Launch + `q` quit (verifies alt-screen enter/leave + headers)
  - Ctrl-C exit
  - `s` sort cycle
  - Filter mode round-trip (`f` → typed text → Enter → `q`)
  - Kill confirm cancel (`k` → `n` → `q` — never sends `y` so no
    actual signal goes anywhere)
  - Down-arrow CSI sequence (validates multi-byte read path)

  Wired into CI as a new step after `scripts/smoke.sh`. Runs against
  both the regular and DCE'd builds.

### Fixed

- **Input buffer dropping rapidly-arrived keys.** `_tui_read_key`
  was reading up to 4 bytes from stdin in one call but returning
  only the first — so when keys queued during a 100ms render tick
  (rapid typing in Filter mode, or batched keystrokes from any
  source), bytes 2-4 were silently lost. Now uses a 4-byte
  `_tui_input_buf` consumed one event at a time; the main loop
  drains it via `_tui_input_pending()` before re-entering
  `epoll_wait`. CSI arrow detection works at consume-time, not
  read-time, so an arrow embedded in a multi-byte read still
  parses correctly. _Caught by the PTY smoke test on the filter
  round-trip — the test would time out because the trailing `q`
  was being dropped._
- **`_tui_update_winsize` accepting a 0x0 winsize.** When
  `tty_winsize` succeeded but reported 0 rows / 0 cols (Python's
  `pty.fork()` default), chakshu would set `_tui_rows = 0` and
  `_tui_cols = 0`. The status row tried to render at row 0 (which
  terminals interpret as row 1) — stomping the host header — and
  the status text clipped to 0 bytes (nothing visible). Now also
  rejects 0/0, falling through to the cached 24x80 defaults. The
  PTY test sets winsize explicitly via `TIOCSWINSZ` so the layout
  paths are exercised under realistic dimensions.
- **Dispatch refactor.** Extracted the per-key handling out of
  `tui_run` into `_tui_dispatch_key(k)` so the buffer-drain loop
  can share the same dispatch path as the epoll/stdin branch. No
  behavior change beyond the input-buffer fix above.

## [0.2.4] — 2026-05-10 — kill action

A patch release shipping Slice F: the selection finally does
something. `k` on a selected process opens a `Kill PID <N>? [y/N]`
confirm; `y` sends SIGTERM; anything else cancels. q is
intentionally cancel-only inside confirm so an accidental q
during the prompt doesn't quit the whole app.

### Added

- **M2 Slice F — kill key + confirm dialog.** `k` (Normal mode)
  captures the selected row's pid and switches to a new mode
  `TUI_MODE_CONFIRM_KILL`; the status line shows
  `Kill PID <N>? [y/N]`. `y`/`Y` calls `sys_kill(pid, SIGTERM=15)`
  and returns to Normal; any other key cancels back to Normal
  without sending the signal. q intentionally cancels-only inside
  confirm — no accidental quit-while-confirming. Killed processes
  drop off the table on the next refresh tick; selection
  auto-clamps via the render's defensive recompute.
- New globals: `TUI_MODE_CONFIRM_KILL`, `_tui_kill_pid`,
  `TUI_KILL_SIGNUM` (= 15, SIGTERM). `sys_kill(pid, sig)` already
  in stdlib syscalls — no new dep needed.
- Status-line keybind hints now include `[k] kill`.
- Help text shortened to one-line keybind summary.

## [0.2.3] — 2026-05-10 — filter mode

A patch release shipping Slice E.5: a working filter (`f` keybind)
backed by a bottom status line. Filter substring-matches against
both `comm` (fast path, no syscall) and `/proc/<pid>/cmdline` (fall
through), so process-name and arg/path searches both work.
QA-confirmed before tag.

### Fixed

- **Filter now matches cmdline too.** Initial Slice E.5 only checked
  the kernel `comm` field (15-char executable name), so substrings
  containing args or paths — e.g. `claude --dangerously-skip-permissions`,
  `/usr/lib/Xorg`, `--socket /tmp/sddm` — never matched. Filter now
  tries comm first (cheap, in-memory), falls through to a
  `/proc/<pid>/cmdline` read on miss. Comm-first short-circuit means
  typical process-name filters never trigger the per-process file
  read; arg-bearing filters pay ~15ms / 300 procs at 1Hz refresh
  (acceptable). _Caught by user immediately on Slice E.5 first run._

### Added

- **M2 Slice E.5 — filter mode + status line.** New bottom row
  displays keybind hints in Normal mode (`[↑↓] move  [s] sort
  [f] filter  [q] quit`, plus `filter: <buf>` if active) and a
  prompt in Filter mode (`filter: <buf>_  (Enter: apply, Esc:
  clear)`). `f` (in Normal) enters Filter mode; printable chars
  append to the filter buffer, Backspace deletes the last byte,
  Enter exits to Normal (filter persists), Esc clears the filter
  and exits to Normal. Filter is a substring match against each
  process's `comm` field (16-byte cstring already in proc_recs —
  no extra /proc reads per frame). Filter against the full
  cmdline is a future polish item.
- New module globals: `_tui_mode`, `TUI_MODE_NORMAL`,
  `TUI_MODE_FILTER`, `_tui_filter_buf[64]`, `_tui_filter_n`,
  `_tui_filtered_idx[8192]` (1024 u64 indices),
  `_tui_filtered_n`. Selection + viewport now operate in filtered
  space — `_tui_select_down` and the render loop use
  `_tui_filtered_n` instead of `_proc_n`.
- New helpers: `_tui_proc_matches_filter`, `_tui_filter_clear`,
  `_tui_filter_append_byte`, `_tui_filter_backspace`,
  `_tui_render_status`, `_tui_status_append`,
  `_tui_status_append_bytes`. Status text composed into a 256-byte
  stack buffer with terminal-width clipping (no narrow-terminal
  wrap that could trigger the alt-screen scroll bug from Slice E).
- Mode-aware key dispatch in `tui_run` — Filter mode handles
  Esc / Enter / Backspace (0x7f and 0x08) / printable bytes
  (0x20-0x7e); Normal mode keeps q/Ctrl-C/↑/↓/s and adds `f`.

### Changed

- Bottom terminal row reserved for the status line. `max_rows`
  for the process table is now `_tui_rows - 5` (was `_tui_rows - 4`).
  `_tui_select_down` and `tui_render_frame` both updated.
- Post-render clear-to-end now uses `<` instead of `<=` (the status
  row is rewritten unconditionally — don't redundantly wipe it
  first).

## [0.2.2] — 2026-05-09 — M2 Slices D+E + QA pass

A patch release shipping two more M2 slices plus three real bugs
caught by interactive QA on small terminals — none of which would
have shown up in a unit-test-only workflow. The TUI is now fully
adaptive to terminal size: SIGWINCH triggers re-layout, the process
table viewport scrolls under a pinned highlight when there are
more processes than fit, and content never overflows the visible
area.

The big shape change since v0.2.1: chakshu now consumes
[darshana](https://github.com/MacCracken/darshana) **v0.3.0**
(was 0.2.0). darshana grew the chakshu-driven primitives —
`tty_winsize`, `tty_open_signalfd(mask)`, `TTY_SIGMASK_EXIT/WINCH`,
`tty_clear_to_eol/end` — completing Phase 3 of the original TUI
extraction plan. chakshu has zero termios/ANSI code of its own.

### Added

- **M2 Slice E — keybinds (↑/↓ + `s`).** Three new interactions:
  - `↑` / `↓` move row selection within the displayed process table;
    selection is highlighted with reverse-video (CSI 7m / 0m). Clamped
    to `[0, n_visible)` where `n_visible = min(top_n, terminal_rows - 4,
    actual_proc_count)`. Auto-clamps if the visible row count shrinks
    (terminal resized smaller, sort changed, processes exited).
  - `s` cycles the sort key in the order CPU → MEM → PID → NAME → CPU.
    Resets selection to row 0 (the previous index almost certainly
    points to a different process after re-sort).
  - All three trigger an immediate re-render — no waiting for the
    next 1Hz tick. UI feels instant.
- New `_tui_read_key` parses multi-byte CSI escape sequences. Reads
  up to 4 bytes in one syscall (xterm-family terminals send arrow
  sequences as one packet, so the additional bytes are already in
  the kernel buffer when the first byte unblocks). Returns synthetic
  key codes (`KEY_UP`/`KEY_DOWN`/`KEY_LEFT`/`KEY_RIGHT` = 1000-1003,
  above the 0..255 byte range) for arrows; raw byte for everything
  else. Bare Esc returns 0x1b — chakshu currently ignores; Slice E.5
  may repurpose for filter-cancel.
- New module globals: `_tui_sort_key`, `_tui_top_n`,
  `_tui_selected_idx`, `_tui_view_offset`. Promoted from tui_run
  params so any input handler can mutate them and trigger a
  re-render in place. Seeded from CLI flags at tui_run startup.
- **Viewport scrolling.** Selection range is bound by `--top` (and
  actual proc count); terminal height bounds the visible window
  but NOT the navigable range. Pressing ↓ at the bottom-visible
  row scrolls the viewport down so the selection stays in sight;
  ↑ at the top scrolls up. On a 6-row terminal (only 2 process
  rows visible), the user can still navigate through all of
  `--top`'s processes by scrolling. Resize / sort / process exit
  re-clamp `_tui_view_offset` defensively in `tui_render_frame`.

### Fixed

- **Off-by-one in the post-render `tty_move`** that caused the
  alt-screen to scroll up by one line when the process table
  exactly filled the visible area (e.g., `--top 4` on an 8-row
  terminal, or any small terminal at default `--top 10`). The
  trailing `tty_move(5 + n, 1) + tty_clear_to_end()` pair was
  moving to row `_tui_rows + 1` — past the bottom — and some
  terminals respond by scrolling the alt-screen, pushing the top
  header off-screen and making the bottom highlight appear to
  vanish. Now guarded with `if (5 + n <= _tui_rows)`. _Caught by
  user interactive testing on a 6-row terminal._
- **Viewport scroll wasn't actually scrolling** in small terminals
  because `tui_render_frame` had a leftover `top_n = max_rows`
  cap from before scrolling existed. That clamped the navigable
  range back to terminal-height — `_tui_select_down` would set
  `_tui_view_offset = 6`, render's defensive last-clamp would see
  `view_offset + max_rows > max_navigable` and reset offset to 0.
  Selection appeared pinned to the bottom-visible row but the
  viewport never advanced past the initial 5 processes. Removed
  the cap; `top_n` now cleanly represents the user's `--top` value
  (navigable range), and `max_rows` separately bounds the visible
  window. _Caught by user interactive testing — selection wouldn't
  reach processes 6-10 on a 9-row terminal with --top 10._
- **Cmdline auto-wrap scrolling the alt-screen.** Per-process row
  content (pid + state + cpu% + mem% + cmdline) wasn't bounded by
  terminal width. Long cmdlines (Xorg's argv is 100+ chars) would
  exceed `_tui_cols`, the terminal would auto-wrap the text to
  the next line, the cursor would advance past `_tui_rows`, and
  the alt-screen would scroll — pushing the host/uptime/load line
  off the top. Headers reappeared on the next 1Hz tick because
  `tty_cursor_home + write` wrote to row 1 again, but each ↓
  keypress that scrolled into a long-cmdline process re-triggered
  the bug. Now clips cmdline to `(_tui_cols - 21)` (the prefix is
  exactly 21 cols wide); bracketed `[comm]` fallback also clips
  for kernel threads. _Caught by user testing on a terminal too
  narrow to fit Xorg's full cmdline._
- New helpers: `_tui_invert_on/off`, `_tui_cycle_sort`,
  `_tui_select_up/down`. The invert pair will promote to darshana
  when a second consumer wants reverse-video.

### Changed

- `tui_render_frame` is now parameterless — reads `_tui_sort_key`,
  `_tui_top_n`, `_tui_selected_idx` from globals. Selection clamp
  happens inside the render so any caller (refresh tick, keypress,
  WINCH) gets correct behavior.

- **M2 Slice D — SIGWINCH + dynamic window size.** TUI layout now
  adapts to the actual terminal dimensions. A second signalfd
  (separate from the exit-signalfd for clearer dispatch — fd
  identity == intent) routes SIGWINCH to the epoll set; on resize,
  the loop drains the fd, calls `tty_winsize` to refresh cached
  rows/cols, full-clears the alt-screen, and re-renders. The process
  table is capped at `(rows - 4)` so it never overflows the visible
  area regardless of `--top`. New module globals `_tui_rows` /
  `_tui_cols` (default 24×80) populated at startup and on every
  WINCH event — render-time cost is one variable read instead of a
  per-frame ioctl.
- New `_tui_update_winsize()` helper.
- Phase 3 of the original TUI extraction plan **complete**: the
  signal/clear inline helpers from Slices B+C are gone, replaced
  by their darshana 0.3.0 equivalents. chakshu now delegates all
  TTY work — termios, ANSI, cursor positioning, signalfd, winsize,
  partial-clear — entirely to darshana.

### Changed

- **darshana dep bumped 0.2.0 → 0.3.0** (`cyrius.cyml [deps.darshana]`).
  Brings in `tty_winsize`, `tty_open_signalfd(mask)`,
  `TTY_SIGMASK_EXIT/WINCH`, `tty_clear_to_eol`, `tty_clear_to_end`.
- **Inline helpers removed in favor of darshana:**
  - `_tui_open_exit_signalfd` → `tty_open_signalfd(TTY_SIGMASK_EXIT)`
  - `_tui_clear_eol` → `tty_clear_to_eol` (5 call sites updated)
  - `_tui_clear_to_end` → `tty_clear_to_end` (1 call site)
  - `TUI_EXIT_SIGMASK` const removed (now `TTY_SIGMASK_EXIT` in darshana)
  - `_tui_print_cstr` removed (unused since Slice C's render replaced
    the placeholder paint)

## [0.2.1] — 2026-05-09 — M2 in-progress checkpoint

A patch release shipping the first three M2 slices — chakshu now has
a working interactive TUI. v0.5.0 (per the roadmap) closes M2 with
SIGWINCH, keybinds, kill-with-confirm, `--pid`, color, and the PTY
smoke gate. v0.2.x patches mark intermediate ship-able checkpoints.

The big shape change since v0.2.0: bare `shu` (no args) now launches
a full-screen TUI on the alt-screen at 1 Hz refresh, powered by the
new [darshana](https://github.com/MacCracken/darshana) library.
chakshu has no termios code of its own — `darshana` owns that layer.
`shu -p` (plain snapshot) is unchanged.

### Added

- **M2 Slice C — render loop + real layout.** The TUI now refreshes
  every 1 second (configurable via `--rate <Hz>`, integer 1-10).
  `epoll_wait` runs with a finite timeout — on timeout it re-renders
  the frame; stdin and signalfd dispatch unchanged from Slice B.
  Layout matches plain mode: row 1 host/up/load, row 2 mem,
  row 3 cpu/disk/net deltas, row 4 process-table header, rows 5-N
  process rows. Cursor positioned with `tty_move` per row + clear-
  to-eol so successive frames overwrite cleanly.
- New `tui_render_frame(sort_key, top_n)` — duplicates the M1
  snapshot data gather + format with TUI-friendly output (no
  `\n` since OPOST is cleared). Uses the same proc.cyr / processes.cyr
  parsers and the same 100ms inter-sample window. ~150 LoC of
  duplication with snapshot.cyr, marked as a future-refactor
  candidate (extract a shared "snapshot data" core that both plain
  mode and TUI render from).
- New `_tui_clear_eol` / `_tui_clear_to_end` — inline ANSI helpers
  (CSI K and CSI J). Two more darshana-extraction candidates when
  partial-clear gets a second consumer.
- New `--rate <Hz>` CLI flag with validation (1-10 integer; rejects
  `0`, `>10`, and non-numeric like `foo`). Help text updated.
- Bare `shu` now falls through to a single dispatch path at the
  bottom of `main()` instead of short-circuiting at the top —
  removes the previous bug where the args-loop accumulators weren't
  declared yet at the bare-invocation branch.

- **M2 Slice B — signal-safe cleanup.** The TUI now multiplexes stdin
  and a signalfd via epoll, so external SIGHUP / SIGINT / SIGTERM
  (`kill <pid>` from another terminal, parent shell HUP, etc.)
  trigger `_tui_teardown` instead of leaving the terminal in
  raw + alt-screen + cursor-hidden state. Setup degrades gracefully
  if signalfd or epoll fails — falls back to the Slice A direct-stdin
  loop so the binary still launches with reduced signal handling
  rather than refusing.
- New `_tui_open_exit_signalfd()` helper in tui.cyr: blocks the exit
  signals via `sys_sigprocmask` (`TUI_EXIT_SIGMASK = 0x4003` for
  HUP/INT/TERM) and creates a signalfd that delivers them. Belongs
  in darshana proper as the "guaranteed cleanup at exit" primitive
  any TUI consumer would want; lives in chakshu for slice-B velocity
  and is structured to extract mechanically when cyim asks.
- Avoided the `rt_sigaction` x86_64 sa_restorer trampoline trap by
  using signalfd instead of synchronous signal handlers — pure
  syscall, no inline assembly needed.

- **M2 Slice A — minimum viable TUI.** Bare `shu` invocation now
  enters the alt-screen + raw mode via darshana, paints a placeholder,
  and reads input one byte at a time. Exits cleanly on `q` or Ctrl-C
  (the latter arrives as byte 0x03 because `tty_apply_raw_flags`
  clears ISIG — same convention as vim). On non-TTY stdin (CI runners,
  `shu < /dev/null`), `tty_raw` fails and we exit 1 with a stderr
  message pointing the user at `-p` for plain mode.
- New `src/tui.cyr` — `tui_run()` plus `_tui_print_cstr` /
  `_tui_read_key` / `_tui_teardown` helpers. Slices B–G grow this:
  signal-safe cleanup (B), real refresh loop reusing the M1 snapshot
  (C), SIGWINCH (D), keybinds (E), kill-with-confirm (F), `--pid`
  focus + color + PTY smoke (G).
- **darshana 0.2.0 wired in.** `cyrius.cyml` now declares
  `[deps.darshana]` git+tag+modules pointing at the published v0.2.0
  release; `cyrius deps` resolves `dist/darshana.cyr` into
  `lib/darshana.cyr` and `cyrius.lock` records the SHA256. The TTY
  primitives (`tty_raw`, `tty_cooked`, `tty_alt_enter/leave`,
  `tty_clear`, `tty_cursor_*`, `tty_move`) all come from darshana —
  chakshu has no termios code of its own.

### Changed

- Bare `shu` no longer prints `--help`; it launches the TUI per the
  design-spec. `--help` still works for the help text. Smoke updated:
  the prior `bare → exit 0` assertion is now `bare in non-TTY →
  exit 1 with 'not a TTY' stderr`.

- **Cyrius toolchain pin bumped 5.9.32 → 5.10.20** (`cyrius.cyml [package].cyrius`). Coordinated with the [darshana](https://github.com/MacCracken/darshana) v0.1.0 scaffold (which chakshu picks up at M2/Phase 5 of the TUI extraction plan); both repos move together. Build/test/smoke verified green at the new pin: 57/57 tests pass, `shu -p` wall ~108 ms.

### Fixed

- CI Test step uses explicit `cyrius test tests/chakshu.tcyr` rather than bare `cyrius test`. The bare form's auto-discovery failed in darshana's CI on the 5.10.20 toolchain artifact (`No .tcyr files found in tests/tcyr/ or tests/` despite the file being checked in); chakshu would have hit the same regression on its next CI run. Documented form per `cyrius help test` is `cyrius test <test.cyr>` — using it explicitly removes the discovery surface from CI.

## [0.2.0] — 2026-05-07 — M1 close

The plain-snapshot milestone. `shu -p` is now a complete single-frame
system view — header + memory + cpu/disk/net rates + top-N process
table — pipeable, deterministic, sub-30 ms work-budget on the dev box.
Replaces `htop -d 1 -t -n 1` for the "what's the box doing right now?"
use case from a script. Interactive TUI is the M2 work.

Output shape (default `shu -p`):

```
host: archaemenid  up: 0d 01:33  load: 1.15 0.74 0.64
mem:  2994 MiB used / 61193 MiB total
cpu:  4%   disk: rd 0 B/s wr 0 B/s   net: rx 22 KiB/s tx 21 KiB/s
   PID S  CPU%  MEM% CMD
  3037 S    29     0 claude --dangerously-skip-permissions
  ...
```

### Added

- **Slice A — single-read fields.** Lines 1–2 of `-p`. Reads
  `/proc/sys/kernel/hostname`, `/proc/uptime`, `/proc/loadavg`,
  `/proc/meminfo`. Uptime formatted `Nd HH:MM`; mem in MiB used / total.
- **Slice B — delta-source line.** Line 3 of `-p`. Two samples 100 ms
  apart (`chrono.sleep_ms`); aggregates `/proc/stat` first cpu line
  (idle = idle + iowait), `/proc/diskstats` summed sectors × 512 across
  non-loop/ram/zram/dm-/mdN devices, `/proc/net/dev` summed bytes
  across non-loopback interfaces. Auto-unit rate formatter
  (B/s → KiB/s → MiB/s → GiB/s).
- **Slice C — process table.** Walks `/proc/<pid>/stat` twice (paired
  with the slice B 100 ms window — no extra latency). Per-process CPU%
  in the htop convention (per-core × 100 max, so a thread pegging one
  core reads 100 % regardless of how many cores are idle). Columns
  `PID S CPU% MEM% CMD`; MEM% = rss_pages × page-size / mem_total.
  `map_u64` for pid → ticks lookup across samples; insertion sort
  on the records array.
- **Slice D — `--sort` / `--top` / cmdline / M1 close.**
  - `--sort cpu|mem|pid|name` (default cpu). CPU/MEM descending,
    PID/NAME ascending. Pluggable comparator so M2 can grow the key
    set without touching the walker.
  - `--top N` (default 10). Negative or zero rejected with EXIT_USAGE.
  - CMD column now reads `/proc/<pid>/cmdline` (null separators →
    spaces) for the displayed top-N rows only. Kernel threads (empty
    cmdline) fall back to `[<comm>]` per htop convention. Caps reads
    at N per snapshot, not one per pid.
  - Mode-flag accumulation refactor in `main.cyr` so `--sort mem -p`
    works (CLI parsing collects flags, then dispatches).
  - `eprint_cstr` helper — strlen-based stderr writes, no manual
    byte counts.

### Module layout

- `src/main.cyr` — CLI parse + mode dispatch.
- `src/proc.cyr` — `/proc` read + parse layer (single-read fields,
  delta-source aggregates, `/proc/<pid>/stat` parser, helpers).
- `src/processes.cyr` — pid walker, sample-1/sample-2 orchestration,
  sort, top-N renderer with cmdline reads.
- `src/snapshot.cyr` — `-p` mode: assembles the three header lines
  and calls processes_render for the table.

### Fixed

- `_proc_next_uint` previously stalled on `-1` (the `tpgid` field in
  `/proc/<pid>/stat` for processes with no controlling tty), silently
  returning 0 for every subsequent field. Now consumes a leading `-`
  so signed fields can be skipped past. _Caught by parser unit test
  before integration could mask it._
- Two off-by-one byte counts in stderr literals (em dash in slice A's
  unimplemented message; leading space in `--sort: unknown key '...'`).
  Replaced manual counts with strlen-based `eprint_cstr` everywhere.
  _Second one caught by reading the user-visible error output._

### Tooling

- **CI/release workflows.** `.github/workflows/ci.yml` (three jobs:
  build-and-test → lint → tests → smoke → DCE parity; security scan;
  docs + version-consistency) and `.github/workflows/release.yml`
  (semver-tag-triggered, gates on CI via `workflow_call`, version-verify
  against tag, build matrix, source tarball, GH release with body
  extracted from the matching CHANGELOG section). Patterned on owl's
  CI; scoped to chakshu's M1 surface (no fuzz/bench/PTY harnesses yet).
- `scripts/smoke.sh` — 17-gate end-to-end exerciser of the closed
  M0+M1 surface. Locks down: version/help short-long parity, exit-code
  matrix (unknown=2, unimplemented=1, usage=2), `-p` line shape
  (host/mem/cpu/PID-header order), `--top` validation, `--sort` keys
  (incl. ASC pid ordering check), pipe sanity, wall-time budget.
  Runs under bash (uses `<(...)` and `$'\x...'` escapes — not posix sh).
- Version consistency in CI now closed-loop: VERSION = CHANGELOG
  section header = cyrius.cyml `${file:VERSION}` indirection =
  CHAKSHU_VERSION literal. CI fails closed on drift.

### Tests

- 57 assertions across 13 groups, up from 10 at scaffold close.
  Coverage: meminfo/uptime/loadavg/trim helpers; aggregate cpu line;
  diskstats + exclusion rules (incl. `mdctl` not-excluded edge case);
  netdev + lo exclusion; ncores counting; pid name validator; path
  builder; `/proc/<pid>/stat` parser including `(foo (bar) baz)`
  comm with internal parens; signed-field skip via the `-1` bug fix.

### Performance

- 110 ms wall (~100 ms sample window + ~10 ms work) on dev box.
  Roadmap M1 perf gate was `< 30 ms` per frame (work portion); met
  with 3× margin.
- Binary size: 141 KB (was 85 KB at M0; +56 KB for proc/snapshot/
  processes modules + chrono + hashmap + vec).

## [0.1.0] — 2026-05-07

Initial scaffold.

### Added

- Repo structure: `src/`, `docs/`, `tests/`, root metadata.
- `cyrius.cyml` manifest pinned to Cyrius 5.9.32; binary output `shu`.
- Stdlib footprint declared for the M0–M2 arc (`syscalls`, `fs`, `termios`, `time`, `process`, `args`, `hashmap`, etc.).
- `docs/design-spec.md` — name etymology, scope, /proc data sources, TUI layout, AI integration plan.
- `docs/development/roadmap.md` — M0 through M5 milestones to v1.0.
- `docs/development/state.md` — current toolchain pin and active milestone.
- `src/main.cyr` skeleton with `--help` and `--version`.
- `tests/chakshu.tcyr` smoke test.
- ADR 0001: binary name `shu` (System Health Utility — Sanskrit *chak**shu*** contraction; `ctop` considered and rejected to avoid `bcicen/ctop` namespace conflict).

### Notes

- No system-monitor functionality yet. Use `htop` or `btop` from the Bazaar in the meantime.
- The scaffold's `cyrius.cyml` declared `time` (real name: `chrono`) and `termios` (no toolchain equivalent — TUI lib extraction is M2 work, recorded in roadmap M2). Both fixed in v0.2.0; see that entry's _Fixed_ section.
- The scaffold's `src/main.cyr` was wired against an imaginary stdlib API (`args_count` / `args_get` / `str_eq` / 1-arg `print`); rewritten against the real surface in v0.2.0.
