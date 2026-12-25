#!/usr/bin/env python3
# hoosh-stub smoke — stand up a tiny OpenAI-shaped HTTP gateway, point
# `shu-ai --explain` and the `?` overlay at it, and assert they surface the
# answer. This is the design-spec §10 / roadmap "--explain returns something
# model-shaped" gate.
#
# Covers the hoosh HTTP client END-TO-END without a real gateway: sandhi
# POST → `/v1/chat/completions`, OpenAI-`content` extraction, and the
# bearer-token header (hoosh 2.3.5 auth).
#
# v0.12.2: the `?` overlay too, under a real PTY. ⛔ The stub never closes a
# streamed reply. The overlay has to end by itself: at `[DONE]`, on a key, or on
# a signal. Until v0.12.2 it ended only when the gateway hung up, and no test
# noticed: against a gateway that does not, the answer stayed on the screen and
# neither Esc, q nor SIGTERM did anything. Whether a real model's answer is
# readable there still needs eyes (tests/MANUAL.md §6).
#
# Usage: python3 tests/hoosh_stub_smoke.py [path/to/shu-ai]
import http.server, json, os, signal, socket, subprocess, sys, threading, time

from integration_smoke import drive

ANSWER = "stub says: this process looks idle"
# Asked for this model, the stub sends the head of a stream and nothing after it,
# as a gateway does while the model is loading.
SILENT_MODEL = "silent-model"
# Asked for this one, it streams words without a pause and without an end.
ENDLESS_MODEL = "endless-model"
seen = {"path": None, "auth": None, "stream": None, "model": None}


class Handler(http.server.BaseHTTPRequestHandler):
    # sandhi's HTTP client speaks 1.1; the BaseHTTPRequestHandler default
    # is 1.0, which sandhi's response parser rejects (reads as status 0 →
    # chakshu treats it as a transport failure). 1.1 needs Content-Length
    # on every response, which we set below.
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def do_POST(self):
        seen["path"] = self.path
        seen["auth"] = self.headers.get("Authorization")
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n).decode("utf-8", "replace")
        try:
            req = json.loads(body)
        except Exception:
            req = {}
        seen["stream"] = req.get("stream", False)
        seen["model"] = req.get("model")

        if self.path != "/v1/chat/completions":
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if seen["stream"]:
            # OpenAI SSE: a few content deltas, then the [DONE] sentinel.
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.flush()
            # Not for the client to see: after do_POST the server waits for a
            # second request on this connection, until the client closes it.
            self.close_connection = False
            if seen["model"] == SILENT_MODEL:
                return
            while seen["model"] == ENDLESS_MODEL:
                ev = json.dumps({"choices": [{"delta": {"content": "again "}}]})
                try:
                    self.wfile.write(f"data: {ev}\n\n".encode())
                except OSError:          # the client has gone
                    self.close_connection = True
                    return
                time.sleep(0.01)
            for piece in ["stub ", "says ", "streamed"]:
                ev = json.dumps({"choices": [{"delta": {"content": piece}}]})
                self.wfile.write(f"data: {ev}\n\n".encode())
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        else:
            payload = json.dumps(
                {"choices": [{"message": {"content": ANSWER}}]}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def overlay(binary, label, events, want, unwanted, fails):
    """Drive the `?` overlay with `events` and check what it drew and that shu
    then ended by itself with exit 0. `events` are drive()'s: a pair waits until
    its first half is on the screen. Sorted by pid the selected row is pid 1; by
    CPU it can be a process that has gone before the overlay reads it."""
    try:
        out, rc = drive([(b"PID USER", b"?")] + events,
                        args=["--sort", "pid", "--color", "never"],
                        timeout=20.0, shu_path=os.path.abspath(binary))
    except TimeoutError as e:
        fails.append(f"overlay, {label}: {e}")
        return
    if rc != 0:
        fails.append(f"overlay, {label}: exit {rc}, wanted 0")
    text = out.split(b"(Esc/q cancels)", 1)[-1]
    if want not in text:
        fails.append(f"overlay, {label}: no {want!r} in {text[:300]!r}")
    if unwanted is not None and unwanted in text:
        fails.append(f"overlay, {label}: {unwanted!r} in {text[:300]!r}")


def overlay_scenarios(binary, url, env, fails):
    os.environ.update(env)
    opened = b"(Esc/q cancels)"
    # Leave the overlay with a key, then shu with q.
    leave = [(b"[any key to close]", b"x"), b"q"]

    # The answer is whole at [DONE], on a connection that stays open.
    overlay(binary, "a whole answer", leave, b"stub says streamed", b"cancelled.", fails)
    if seen["stream"] is not True:
        fails.append(f"overlay: the request did not ask for a stream (got {seen['stream']!r})")

    # A key stops an answer that is still coming. The words come faster than the
    # overlay looks for keys in a silence, so this is the look at each event.
    os.environ["CHAKSHU_MODEL"] = ENDLESS_MODEL
    overlay(binary, "Esc in an answer", [(b"again again", b"\x1b")] + leave,
            b"again", b"cancelled.", fails)

    # Silence after the head: a key and a signal are both heard in it.
    os.environ["CHAKSHU_MODEL"] = SILENT_MODEL
    for key in (b"\x1b", b"q"):
        overlay(binary, f"{key!r} in a silence", [(opened, key)] + leave,
                b"cancelled.", b"hoosh unavailable", fails)
    overlay(binary, "SIGTERM in a silence",
            [(opened, lambda pid: os.kill(pid, signal.SIGTERM))], b"cancelled.", None, fails)

    # A gateway that refuses is still reported, with the context.
    os.environ["CHAKSHU_HOOSH_URL"] = url + "/wrong"
    overlay(binary, "a 404", leave, b"hoosh unavailable", b"cancelled.", fails)


def main():
    binary = sys.argv[1] if len(sys.argv) > 1 else "ai/build/shu-ai"
    port = free_port()
    # Threading server so HTTP/1.1 keep-alive connections don't block.
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    url = f"http://127.0.0.1:{port}/v1/chat/completions"
    env = dict(
        os.environ,
        CHAKSHU_HOOSH_URL=url,
        CHAKSHU_HOOSH_TOKEN="smoke-tok",
        CHAKSHU_MODEL="stub-model",
    )
    try:
        # pid 1 always exists; --explain is the non-interactive one-shot.
        out = subprocess.run(
            [binary, "--explain", "1"],
            capture_output=True, text=True, env=env, timeout=30,
        )
        one_shot = dict(seen)
        fails = []
        overlay_scenarios(binary, url, env, fails)
    finally:
        srv.shutdown()

    if ANSWER not in out.stdout:
        fails.append(f"answer not surfaced on stdout\n    stdout={out.stdout!r}\n    stderr={out.stderr!r}")
    if one_shot["path"] != "/v1/chat/completions":
        fails.append(f"gateway hit wrong path: {one_shot['path']!r}")
    if one_shot["auth"] != "Bearer smoke-tok":
        fails.append(f"bearer token not sent (got {one_shot['auth']!r})")
    if one_shot["model"] != "stub-model":
        fails.append(f"model not threaded through (got {one_shot['model']!r})")

    if fails:
        print(f"hoosh-stub smoke: FAIL ({binary})")
        for f in fails:
            print(f"  - {f}")
        sys.exit(1)
    print(f"hoosh-stub smoke: PASS ({binary}) — answer surfaced; Bearer + model + path verified; "
          "the ? overlay ends at [DONE], on Esc, q and SIGTERM, and reports a 404")


if __name__ == "__main__":
    main()
