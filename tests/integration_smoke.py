#!/usr/bin/env python3
"""End-to-end smoke for chakshu's TUI.

Spawns shu under a real PTY (so tty_raw succeeds) and drives recorded
key-event sequences. Validates Slices A-F end-to-end:
    A — alt-screen entry, q/Ctrl-C exit, clean teardown
    C — render loop produces the expected lines
    E — sort cycle (`s`)
    E.5 — filter mode (`f` + typed text + Enter)
    F — kill key + cancel path (`k` then anything-but-y)

Patterned on cyim/tests/integration_smoke.py. Each "key event" is one
os.write call so multi-byte sequences (arrow keys → ESC [ A/B/C/D)
arrive atomically and chakshu's _tui_read_key sees them as one CSI
sequence rather than three separate bytes.

Run:
    python3 tests/integration_smoke.py [path/to/shu]
Default binary: ../build/shu relative to this file.
"""

import fcntl
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time

SHU_DEFAULT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "build", "shu"
)


def drive(key_events, args=None, timeout=5.0, shu_path=SHU_DEFAULT):
    """Spawn shu under a PTY, send key_events one-by-one, drain output,
    wait for exit. Returns (output_bytes, exit_code).

    key_events is a list of bytes; each element is sent as a single
    os.write call (so 3-byte arrow sequences land as one packet).
    A short pause after each write lets the input loop consume the
    bytes before the next event arrives.

    An element may also be a pair (needle, bytes): those bytes are sent only
    once the output holds `needle`. Use it for a key that answers something on
    the screen. On a loaded machine the pause above is shorter than one frame,
    and a key that is sent before its prompt is drawn is typeahead, which the
    kill confirm throws away on purpose.

    In place of the bytes an element may hold a function: it is called with
    the pid of shu. tests/hoosh_stub_smoke.py sends a signal that way.
    """
    if args is None:
        args = []

    pid, fd = pty.fork()
    if pid == 0:
        # Child — replace with shu. PTY is wired to stdin/stdout/stderr.
        os.execv(shu_path, [shu_path] + args)

    # Set the PTY size so chakshu's tty_winsize returns sensible
    # rows/cols. Without this, pty.fork() leaves the slave at 0x0
    # and chakshu's defensive default (24x80) kicks in — but we
    # want the test to exercise winsize-aware layout for real.
    # struct winsize: rows, cols, xpix, ypix (all u16).
    winsz = struct.pack("HHHH", 24, 80, 0, 0)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, winsz)

    # Parent — interleave writes (key events) with reads (output drain).
    deadline = time.time() + timeout
    sink = bytearray()
    next_event = 0

    # Initial settle: chakshu's first frame includes a 100ms sample
    # window. Sending the first key before that completes is fine
    # (the byte queues in the PTY buffer until epoll_wait reads it),
    # but a tiny delay here makes the substring-match assertions
    # below see the rendered headers consistently.
    time.sleep(0.15)

    while True:
        if time.time() > deadline:
            try:
                os.kill(pid, 9)
                os.waitpid(pid, 0)
            except OSError:
                pass
            raise TimeoutError(
                f"shu did not exit within {timeout}s; "
                f"sent {next_event}/{len(key_events)} events; "
                f"output so far ({len(sink)} bytes): {bytes(sink)[-300:]!r}"
            )

        # Reap if exited.
        try:
            wpid, status = os.waitpid(pid, os.WNOHANG)
            if wpid == pid:
                # Drain anything still buffered.
                try:
                    while True:
                        chunk = os.read(fd, 4096)
                        if not chunk:
                            break
                        sink.extend(chunk)
                except OSError:
                    pass
                rc = os.waitstatus_to_exitcode(status)
                return bytes(sink), rc
        except ChildProcessError:
            return bytes(sink), 0

        ready_r, _, _ = select.select([fd], [], [], 0.05)
        if fd in ready_r:
            try:
                chunk = os.read(fd, 4096)
                if chunk:
                    sink.extend(chunk)
            except OSError:
                pass

        if next_event < len(key_events):
            event = key_events[next_event]
            if isinstance(event, tuple):
                needle, event = event
                if needle not in sink:
                    continue
            try:
                if callable(event):
                    event(pid)
                else:
                    os.write(fd, event)
                next_event += 1
                # Brief pause so the TUI's input loop reads/processes
                # this event before the next arrives.
                time.sleep(0.05)
            except OSError:
                pass


def fail(label, msg):
    print(f"  FAIL: {label}: {msg}")


def passed(label):
    print(f"  ok: {label}")


def expect_in(label, needle, haystack, failures):
    if needle in haystack:
        passed(label)
    else:
        fail(label, f"missing {needle!r} in output (last 200 bytes: {haystack[-200:]!r})")
        failures.append(label)


def expect_rc(label, rc, want, failures):
    if rc == want:
        passed(label)
    else:
        fail(label, f"exit code {rc}, want {want}")
        failures.append(label)


def _watch_scenario(shu_path):
    """Drive `shu --watch --watch-path <fixture>` under a PTY: assert the panel renders the
    events already present, then append a NEW record and assert it appears
    without a restart. Returns (ok, reason)."""
    import re
    import signal
    import tempfile

    fixture = tempfile.NamedTemporaryFile(
        mode="w", suffix=".jsonl", prefix="chakshu-watch-", delete=False)
    fixture.write(
        '{"id":"a","timestamp":"2026-08-25T00:49:17Z","event_type":"MaliciousPayload",'
        '"source":"phylax","agent_id":null,"threat_level":"Critical",'
        '"description":"entropy 7.94 in /tmp/x","metadata":{},"resolved":false}\n')
    fixture.close()
    path = fixture.name

    pid, fd = pty.fork()
    if pid == 0:
        os.execv(shu_path, [shu_path, "--watch", "--watch-path", path])
        os._exit(1)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 100, 0, 0))
    flags = fcntl.fcntl(fd, fcntl.F_GETFL)
    fcntl.fcntl(fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)

    buf = b""
    deadline = time.time() + 5.0
    while b"\x1b[?1049h" not in buf and time.time() < deadline:
        try:
            buf += os.read(fd, 65536)
        except (BlockingIOError, OSError):
            time.sleep(0.05)
    time.sleep(0.8)

    # Append while the panel is live.
    with open(path, "a") as fh:
        fh.write('{"timestamp":"2026-08-25T03:33:33Z","event_type":"TrustViolation",'
                 '"threat_level":"High","description":"live append while watching"}\n')
    time.sleep(2.0)
    try:
        buf += os.read(fd, 200000)
    except (BlockingIOError, OSError):
        pass
    try:
        os.write(fd, b"q")
    except OSError:
        pass
    time.sleep(0.4)
    try:
        buf += os.read(fd, 200000)
    except (BlockingIOError, OSError):
        pass
    rc = None
    try:
        _, status = os.waitpid(pid, 0)
        rc = os.WEXITSTATUS(status)
    except (ChildProcessError, OSError):
        pass
    if rc is None:
        try:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        except (ProcessLookupError, ChildProcessError, OSError):
            pass
    try:
        os.close(fd)
    except OSError:
        pass
    try:
        os.unlink(path)
    except OSError:
        pass

    text = re.sub(rb"\x1b\[[0-9;?]*[a-zA-Z]", b"", buf).decode("utf8", "replace")
    if "anomaly stream" not in text:
        return (False, "panel header missing")
    if "MaliciousPayload" not in text:
        return (False, "pre-existing event not rendered")
    if "live append while watching" not in text:
        return (False, "appended event not picked up (follow is broken)")
    if rc != 0:
        return (False, f"q exited {rc}, want 0")
    return (True, "")


def _capture_escapes(shu_path, flags, env=None):
    """Run the TUI briefly under a PTY and return the raw output, so a test can
    assert on which SGR escapes actually reached the terminal."""
    import signal

    child_env = dict(os.environ)
    child_env.setdefault("TERM", "xterm")
    if env:
        child_env.update(env)
    pid, fd = pty.fork()
    if pid == 0:
        os.environ.clear()
        os.environ.update(child_env)
        os.execv(shu_path, [shu_path] + flags + ["--rate", "2"])
        os._exit(1)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
    flg = fcntl.fcntl(fd, fcntl.F_GETFL)
    fcntl.fcntl(fd, fcntl.F_SETFL, flg | os.O_NONBLOCK)
    buf = b""
    deadline = time.time() + 2.5
    while time.time() < deadline:
        try:
            buf += os.read(fd, 65536)
        except (BlockingIOError, OSError):
            time.sleep(0.05)
    try:
        os.write(fd, b"q")
    except OSError:
        pass
    time.sleep(0.3)
    try:
        os.kill(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
    except (ProcessLookupError, ChildProcessError, OSError):
        pass
    try:
        os.close(fd)
    except OSError:
        pass
    return buf.decode("latin1")


def _overlay_signal_exits(shu_path):
    """Open the `?` overlay, send SIGTERM, and report whether the process
    exited on its own. Gates on the alt-screen escape so it does not race
    startup. Returns True if SIGTERM was honoured."""
    import signal

    pid, fd = pty.fork()
    if pid == 0:
        os.execv(shu_path, [shu_path])
        os._exit(1)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
    flags = fcntl.fcntl(fd, fcntl.F_GETFL)
    fcntl.fcntl(fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)
    buf = b""
    deadline = time.time() + 5.0
    while b"\x1b[?1049h" not in buf and time.time() < deadline:
        try:
            buf += os.read(fd, 65536)
        except (BlockingIOError, OSError):
            time.sleep(0.05)
    time.sleep(0.5)
    try:
        os.write(fd, b"?")
    except OSError:
        pass
    time.sleep(0.8)
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    died = False
    deadline = time.time() + 3.0
    while time.time() < deadline:
        try:
            w, _ = os.waitpid(pid, os.WNOHANG)
            if w == pid:
                died = True
                break
        except (ChildProcessError, OSError):
            died = True
            break
        time.sleep(0.1)
    if not died:
        try:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        except (ProcessLookupError, ChildProcessError, OSError):
            pass
    try:
        os.close(fd)
    except OSError:
        pass
    return died


def _stdout_reader_gone(shu_path, args, nofile=None, keys=b""):
    """v0.11.0. Run the TUI with stdin (and stderr) on a PTY slave but STDOUT ON
    A PIPE — `shu | head -c N` — then make the reader go away once the first
    frame has started, optionally type `keys`, and wait for the process to end.

    Returns (frame_bytes, was_raw, exited, status, lflag_after): `was_raw` is
    whether the terminal really was in raw mode while the reader was still there
    (without it, a "cooked afterwards" verdict proves nothing), `lflag_after` the
    slave's c_lflag once the process is gone — the state the user's shell gets.

    `nofile` caps RLIMIT_NOFILE so that tui_run's epoll_create fails and it runs
    its degraded, signalfd-less loop (the R15 path, reproduced at ulimit -n 5).
    There the reader leaves only once the first frame is complete. SIGPIPE keeps
    its default action in that loop, so a reader that leaves in the middle of a
    frame kills the process in the frame and not in the teardown. That loop never
    refreshes, so after the frame the next write is the teardown's.
    """
    import resource
    import subprocess

    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
    rd, wr = os.pipe()

    def pre():
        if nofile is not None:
            resource.setrlimit(resource.RLIMIT_NOFILE, (nofile, nofile))

    env = dict(os.environ)
    env.setdefault("TERM", "xterm")
    proc = subprocess.Popen([shu_path] + args, stdin=slave, stdout=wr, stderr=slave,
                            env=env, preexec_fn=pre, close_fds=True,
                            start_new_session=True)
    os.close(wr)
    got = b""
    until = b"\x1b[?1049h" if nofile is None else b"[q] quit"
    deadline = time.time() + 10.0
    while time.time() < deadline and until not in got:
        r, _, _ = select.select([rd], [], [], 0.2)
        if r:
            d = os.read(rd, 4096)
            if not d:
                break
            got += d
    time.sleep(0.3)
    was_raw = (termios.tcgetattr(slave)[3] & termios.ICANON) == 0
    os.close(rd)                       # the reader is gone
    if keys:
        time.sleep(0.3)
        os.write(master, keys)
    try:
        status = proc.wait(timeout=5.0)
        exited = True
    except subprocess.TimeoutExpired:
        proc.kill()
        status = proc.wait()
        exited = False
    lflag = termios.tcgetattr(slave)[3]
    os.close(slave)
    os.close(master)
    return got, was_raw, exited, status, lflag


def _kill_scenario(shu_path, burst):
    """Drive `shu --pid <victim>` and answer the kill confirm.

    burst=True  sends "ky" as ONE write (typeahead — must be refused).
    burst=False sends "k", waits for the prompt and past the dwell, then "y"
    (must kill).

    Returns True if the victim survived. Waits for the alt-screen escape
    before sending anything, so the result reflects the confirm gate rather
    than a race against startup.
    """
    import signal
    import subprocess

    victim = subprocess.Popen(["/usr/bin/sleep", "30"])
    try:
        time.sleep(0.3)
        pid, fd = pty.fork()
        if pid == 0:
            os.execv(shu_path, [shu_path, "--pid", str(victim.pid)])
            os._exit(1)
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        flags = fcntl.fcntl(fd, fcntl.F_GETFL)
        fcntl.fcntl(fd, fcntl.F_SETFL, flags | os.O_NONBLOCK)
        buf = b""
        deadline = time.time() + 5.0
        while b"\x1b[?1049h" not in buf and time.time() < deadline:
            try:
                buf += os.read(fd, 65536)
            except (BlockingIOError, OSError):
                time.sleep(0.05)
        time.sleep(0.4)
        try:
            if burst:
                os.write(fd, b"ky")
            else:
                os.write(fd, b"k")
                # The dwell runs from the prompt, not from the keypress.
                deadline = time.time() + 5.0
                while b"[y/N]" not in buf and time.time() < deadline:
                    try:
                        buf += os.read(fd, 65536)
                    except (BlockingIOError, OSError):
                        time.sleep(0.05)
                time.sleep(0.6)
                os.write(fd, b"y")
        except OSError:
            pass
        time.sleep(1.2)
        try:
            os.write(fd, b"q")
        except OSError:
            pass
        time.sleep(0.3)
        try:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        except (ProcessLookupError, ChildProcessError, OSError):
            pass
        try:
            os.close(fd)
        except OSError:
            pass
        return victim.poll() is None
    finally:
        try:
            victim.kill()
            victim.wait()
        except Exception:
            pass


def _utf8_probe():
    """v0.12.1. Start a sleeping process whose cmdline puts a 4-byte UTF-8
    character across every cmdline cut point the TUI has had at 80 columns: the
    table's (80 - (7 + 25) = 48 bytes; 49 before v0.12.1 widened the PID column)
    and the focus panel's (80 - 9 = 71). The cmdline is
    "u8 -c import time; time.sleep(30) " (34 bytes) and then U+1F600
    (F0 9F 98 80) repeated. 14, 15 and 37 bytes into the run are 2, 3 and 1 mod 4,
    so a byte cut lands inside a character at all three. (A 3-byte character
    cannot do it: three consecutive residues mod 3 always include 0.) Its comm is
    `utf8probe`, for the filter. Returns (Popen, temp dir)."""
    d = tempfile.mkdtemp(prefix="shu-u8-")
    link = os.path.join(d, "utf8probe")
    os.symlink(sys.executable, link)
    p = subprocess.Popen(["u8", "-c", "import time; time.sleep(30)", "\U0001F600" * 40],
                         executable=link)
    time.sleep(0.2)
    return p, d


def _utf8_clean(out):
    """None if `out` is well-formed UTF-8, else where it is not."""
    try:
        out.decode("utf-8")
        return None
    except UnicodeDecodeError as e:
        return f"byte {e.start}: {out[max(0, e.start - 12):e.start + 4]!r}"


def _strip_csi(out):
    return re.sub(rb"\x1b\[[0-9;?]*[A-Za-z]", b"", out)


def main():
    shu = sys.argv[1] if len(sys.argv) > 1 else SHU_DEFAULT
    if not os.path.isfile(shu) or not os.access(shu, os.X_OK):
        print(
            f"PTY smoke: {shu} not executable — run "
            f"'cyrius build src/main.cyr build/shu' first",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"PTY smoke: driving {shu}")
    failures = []
    skipped = []

    # ---------------- 1: launch + q quit ----------------
    print("[1] launch + q quit")
    out, rc = drive([b"q"], shu_path=shu)
    expect_rc("q exits 0", rc, 0, failures)
    expect_in("'host:' in render", b"host:", out, failures)
    expect_in("'PID' header in render", b"PID", out, failures)
    expect_in("alt-screen enter (CSI ?1049h)", b"\x1b[?1049h", out, failures)
    expect_in("alt-screen leave (CSI ?1049l)", b"\x1b[?1049l", out, failures)
    # v0.11.0: the teardown's writes, in darshana 1.1.4's order and ending in an
    # SGR reset (tty_cooked() comes first but writes nothing). v0.10.3 emitted no
    # reset here.
    expect_in("teardown writes cursor-show, alt-leave, SGR 0 in that order",
              b"\x1b[?25h\x1b[?1049l\x1b[0m", out, failures)

    # ---------------- 2: Ctrl-C exit ----------------
    print("[2] Ctrl-C exit")
    out, rc = drive([b"\x03"], shu_path=shu)
    expect_rc("Ctrl-C exits 0", rc, 0, failures)

    # ---------------- 3: sort cycle (s, q) ----------------
    print("[3] sort cycle")
    out, rc = drive([b"s", b"q"], shu_path=shu)
    expect_rc("s + q exits 0", rc, 0, failures)
    expect_in("'PID' header still present after sort", b"PID", out, failures)

    # ---------------- 4: filter mode round-trip ----------------
    # f → type "init" → Enter (apply, back to Normal) → q
    print("[4] filter mode round-trip")
    out, rc = drive(
        [b"f", b"i", b"n", b"i", b"t", b"\r", b"q"],
        shu_path=shu,
    )
    expect_rc("filter round-trip exits 0", rc, 0, failures)
    expect_in("'filter' label in status line", b"filter", out, failures)

    # ---------------- 5: kill confirm cancel ----------------
    # k (capture pid) → n (cancel — anything-but-y) → q
    # SAFETY: this never sends 'y' so no signal is ever sent.
    # `n` waits for the prompt: arming the confirm flushes whatever was typed
    # before it, so on a busy host a timed `n` and `q` were both thrown away and
    # shu went on waiting for an answer.
    print("[5] kill confirm cancel")
    out, rc = drive([b"k", (b"[y/N]", b"n"), b"q"], shu_path=shu)
    expect_rc("k + n + q exits 0", rc, 0, failures)
    expect_in("'Kill PID' confirm shown", b"Kill PID", out, failures)
    expect_in("'[y/N]' prompt shown", b"[y/N]", out, failures)

    # ---------------- 6: arrow key (CSI sequence) ----------------
    # ESC [ B (down arrow) sent atomically as one PTY write so
    # _tui_read_key sees the full sequence in one read. Verifies the
    # multi-byte CSI parsing path works under PTY too.
    print("[6] down-arrow + q")
    out, rc = drive([b"\x1b[B", b"q"], shu_path=shu)
    expect_rc("↓ + q exits 0", rc, 0, failures)

    # ---------------- 7: --pid focus mode ----------------
    # Spawn `shu --pid 1` (init always exists). Verifies the focus
    # render path produces the expected "PID 1" header + cmdline
    # label, and that q still exits cleanly from focus mode.
    print("[7] --pid focus mode (init)")
    out, rc = drive([b"q"], args=["--pid", "1"], shu_path=shu)
    expect_rc("--pid 1 + q exits 0", rc, 0, failures)
    expect_in("'PID 1' header in focus view", b"PID 1", out, failures)
    expect_in("'cmdline:' label in focus view", b"cmdline:", out, failures)
    expect_in("focus-mode status hint", b"focus mode", out, failures)

    # ---------------- 8/9: kill-confirm typeahead gate (R9) ----------------
    # v0.7.13 P-1 sweep. A single "ky" burst used to send SIGTERM with the
    # confirm prompt never drawn: tui_run's drain loop dispatches every
    # buffered byte in one pass, so 'k' armed CONFIRM and 'y' answered it in
    # the same tick. It also fired from ordinary typing ("risky" in filter
    # mode) and from pasted text. Reproduced against the pre-fix binary; both
    # halves are asserted here because a gate that blocks typeahead by
    # breaking the real kill would be worse than the bug.
    print("[8] kill confirm: 'ky' burst must NOT kill")
    survived = _kill_scenario(shu, burst=True)
    if not survived:
        fail("'ky' burst killed the target (confirm gate bypassed)", "")
        failures.append("'ky' burst killed the target (confirm gate bypassed)")
    else:
        passed("'ky' burst cancelled, target survived")

    print("[9] kill confirm: human-paced k,y DOES kill")
    survived = _kill_scenario(shu, burst=False)
    if survived:
        fail("human-paced k,y did not kill the target", "")
        failures.append("human-paced k,y did not kill the target")
    else:
        passed("human-paced k,y killed the target")

    # ---------------- 10: '?' overlay closes on a keypress ----------------
    print("[10] '?' overlay opens and closes on a key")
    out, rc = drive([b"?", (b"[any key to close]", b"x"), b"q"], shu_path=shu)
    expect_rc("? + key + q exits 0", rc, 0, failures)

    # ---------------- 11: signal reaches the '?' overlay (R14) ----------
    # v0.7.13 P-1 sweep. The overlay used to park in a bare read(0,..,1) while
    # the TUI's signalfd had HUP/INT/TERM SIG_BLOCKed and nothing drained it,
    # so `kill` was completely inert for as long as the overlay was open — the
    # process looked hung and only SIGKILL ended it. Verified against the
    # pre-fix binary, which ignored SIGTERM here.
    print("[11] SIGTERM reaches the '?' overlay")
    if _overlay_signal_exits(shu):
        passed("SIGTERM with '?' open tears down cleanly")
    else:
        fail("SIGTERM ignored while '?' overlay open", "")
        failures.append("SIGTERM ignored while '?' overlay open")

    # ---------------- 12: --watch panel follows a live stream ----------
    # v0.8.0. The panel must show what is already in the sink AND pick up a
    # record appended while it is running — following is the whole point of a
    # stream mode, and a panel that only renders history is a static file
    # viewer. Uses a real aegis-shaped record.
    print("[12] --watch panel renders and follows")
    ok, why = _watch_scenario(shu)
    if ok:
        passed("--watch shows history and picks up a live append")
    else:
        fail("--watch panel", why)
        failures.append(f"--watch panel: {why}")

    # ---------------- 13: --theme changes the palette ----------------
    # v0.9.2. The light theme is not cosmetic: on a white ground, yellow, cyan
    # and dim are the three ANSI attributes that genuinely fail to read, so
    # light substitutes magenta, blue and normal-weight. Asserting on the WIRE
    # is what makes this checkable — whether it looks better is in MANUAL.md.
    print("[13] --theme light re-tints the unreadable colours")
    # `--sort pid` (v0.11.0): the cyan assertion needs an idle-state (`I`) kernel
    # thread among the visible rows, and the default CPU sort puts the busiest
    # processes there — on a loaded host, none of them idle. The low pids are
    # kthreadd's workers on every Linux, so the pid order is deterministic.
    dark = _capture_escapes(shu, ["--sort", "pid"])
    light = _capture_escapes(shu, ["--theme", "light", "--sort", "pid"])
    ok = True
    why = []
    if "\x1b[36m" not in dark:
        ok = False; why.append("dark theme lost cyan (idle state)")
    if "\x1b[36m" in light:
        ok = False; why.append("light theme still emits cyan")
    if "\x1b[34m" not in light:
        ok = False; why.append("light theme missing blue substitute")
    if "\x1b[2m" not in dark:
        ok = False; why.append("dark theme lost dim (pid column)")
    if "\x1b[2m" in light:
        ok = False; why.append("light theme still emits dim")
    if "\x1b[32m" not in dark or "\x1b[32m" not in light:
        ok = False; why.append("green should be identical in both themes")
    if ok:
        passed("light theme swaps cyan->blue and drops dim; green unchanged")
    else:
        fail("--theme light", "; ".join(why))
        failures.append("--theme light: " + "; ".join(why))

    # ---------------- 14: --color auto actually decides ----------------
    # It used to be a synonym for `always`: three values parsed, two behaviours.
    print("[14] --color auto honours NO_COLOR and TERM")
    plain = _capture_escapes(shu, [], env={"NO_COLOR": "1"})
    dumb = _capture_escapes(shu, [], env={"TERM": "dumb"})
    forced = _capture_escapes(shu, ["--color", "always"], env={"NO_COLOR": "1"})
    ok = True
    why = []
    for label, cap in (("NO_COLOR", plain), ("TERM=dumb", dumb)):
        for colour in ("\x1b[31m", "\x1b[32m", "\x1b[33m", "\x1b[35m", "\x1b[36m", "\x1b[2m"):
            if colour in cap:
                ok = False; why.append(f"{label} still emitted {colour!r}")
                break
    if "\x1b[32m" not in forced:
        ok = False; why.append("--color always did not override NO_COLOR")
    if ok:
        passed("auto disables on NO_COLOR/TERM=dumb; always overrides")
    else:
        fail("--color auto", "; ".join(why))
        failures.append("--color auto: " + "; ".join(why))

    # ---------------- 15: stdout reader goes away mid-run ----------------
    # v0.11.0. `shu | head -c N`: stdin is the terminal, stdout a pipe whose
    # reader leaves. Through v0.10.3 the next frame write raised SIGPIPE, whose
    # default action killed the process with the terminal still RAW. SIGPIPE now
    # rides the exit signalfd (darshana's TTY_SIGMASK_PIPE): the write fails with
    # EPIPE, the loop wakes, and the normal teardown restores the terminal.
    print("[15] stdout pipe reader goes away: terminal restored")
    got, was_raw, exited, status, lflag = _stdout_reader_gone(shu, ["--rate", "5"])
    why = []
    if b"\x1b[?1049h" not in got:
        why.append("never saw the first frame on the pipe")
    if not was_raw:
        why.append("terminal was not raw while running (scenario vacuous)")
    if not exited:
        why.append("process did not exit after its reader left")
    if not (lflag & termios.ICANON) or not (lflag & termios.ECHO):
        why.append(f"terminal left raw (c_lflag={lflag:#x}, exit status {status})")
    if why:
        fail("reader gone", "; ".join(why))
        failures.append("reader gone: " + "; ".join(why))
    else:
        passed(f"exited (status {status}) with ICANON|ECHO restored")

    # ---------------- 16: teardown restores cooked mode FIRST ----------------
    # v0.11.0, darshana 1.1.4's teardown order. With signalfds unavailable (the
    # degraded loop, forced with RLIMIT_NOFILE=5), SIGPIPE keeps its default
    # action, so the FIRST teardown write to a vanished reader kills the process.
    # The old order wrote cursor-show before tty_cooked() and died raw; cooked
    # first, the same death leaves the terminal usable.
    print("[16] teardown restores cooked mode before it writes")
    got, was_raw, exited, status, lflag = _stdout_reader_gone(shu, [], nofile=5, keys=b"q")
    why = []
    if b"[q] quit" not in got:
        why.append("never saw the first complete frame on the pipe")
    if not was_raw:
        why.append("terminal was not raw while running (scenario vacuous)")
    if not exited:
        why.append("process did not exit on q")
    if not (lflag & termios.ICANON) or not (lflag & termios.ECHO):
        why.append(f"terminal left raw (c_lflag={lflag:#x}, exit status {status})")
    if why:
        fail("teardown order", "; ".join(why))
        failures.append("teardown order: " + "; ".join(why))
    else:
        passed(f"q with the reader gone: exit status {status}, ICANON|ECHO restored")

    # ---------------- 17/18: a cmdline cut never splits a character ----------
    # v0.12.1. The CMD column and the focus panel clipped by BYTES, so a UTF-8
    # cmdline could end a row on a lone lead byte. The probe's cmdline straddles
    # both cut points (see _utf8_probe), and the assertion is on the WHOLE output:
    # every byte the TUI wrote is well-formed UTF-8.
    probe, probe_dir = _utf8_probe()
    try:
        print("[17] the CMD column cuts at a character boundary")
        out, rc = drive([b"f"] + [bytes([c]) for c in b"utf8probe"] + [b"\r", b"q"],
                        args=["--color", "never"], shu_path=shu, timeout=8.0)
        expect_rc("filter to the probe + q exits 0", rc, 0, failures)
        expect_in("the probe's row was drawn", b"time.sleep(30) \xf0\x9f\x98\x80", out, failures)
        bad = _utf8_clean(out)
        if bad:
            fail("table cut", "output is not well-formed UTF-8 at " + bad)
            failures.append("table cut: not UTF-8 at " + bad)
        else:
            passed("the table's output is well-formed UTF-8")

        print("[18] the focus panel's cmdline cuts at a character boundary")
        out, rc = drive([b"q"], args=["--pid", str(probe.pid), "--color", "never"],
                        shu_path=shu)
        expect_rc("--pid probe + q exits 0", rc, 0, failures)
        expect_in("the probe's cmdline was drawn", b"time.sleep(30) \xf0\x9f\x98\x80", out, failures)
        bad = _utf8_clean(out)
        if bad:
            fail("focus cut", "output is not well-formed UTF-8 at " + bad)
            failures.append("focus cut: not UTF-8 at " + bad)
        else:
            passed("the focus panel's output is well-formed UTF-8")
    finally:
        probe.kill()
        probe.wait()
        shutil.rmtree(probe_dir, ignore_errors=True)

    # ---------------- 19: a 7-digit pid row aligns to the header ----------------
    # v0.12.1. The PID column was 6 wide and Linux pids reach 7 digits. A real
    # pid 1234567 is made in a private pid namespace (ns_last_pid is writable by
    # the namespace's own root). Unprivileged user namespaces are refused on some
    # CI runners; there the scenario SKIPS, and smoke.sh's -p alignment gate
    # still covers the shared width.
    print("[19] a 7-digit pid row aligns to the 7-wide PID header")
    unshare = shutil.which("unshare")
    ns_ok = unshare is not None and subprocess.run(
        [unshare, "-Urpf", "--mount-proc", "sh", "-c",
         "echo 1234566 > /proc/sys/kernel/ns_last_pid"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    if not ns_ok:
        print("  skip: no unprivileged pid namespace here")
        skipped.append(19)
    else:
        script = ("echo 1234566 > /proc/sys/kernel/ns_last_pid || exit 77; "
                  "sleep 30 & exec \"$0\" --sort pid --color never")
        out, rc = drive([b"", b"", b"q"], args=["-Urpf", "--mount-proc", "sh", "-c", script, shu],
                        shu_path=unshare, timeout=8.0)
        expect_rc("shu in a pid namespace + q exits 0", rc, 0, failures)
        flat = _strip_csi(out)
        expect_in("the header's PID field is 7 wide", b"    PID USER      S  CPU%  MEM% CMD", flat, failures)
        expect_in("pid 1234567 fills it exactly", b"1234567 root ", flat, failures)

    # ---------------- summary ----------------
    print()
    total = 19
    if failures:
        print(f"PTY smoke: FAIL ({len(failures)} of {total} tests)")
        for f in failures:
            print(f"  - {f}")
        sys.exit(1)
    if skipped:
        print(f"PTY smoke: PASS ({total - len(skipped)}/{total}, "
              f"{len(skipped)} skipped: scenario {', '.join(map(str, skipped))})")
        return
    print(f"PTY smoke: PASS ({total}/{total})")


if __name__ == "__main__":
    main()
