"""Start the rough trap and play it from end to end, as one agent and as a team.

    python trial/check_trap.py

With --url, play through a web server that already points at a running trap that
uses the same RUNAROUND_SECRET, and skip the checks that restart it.
"""

import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from archive import build_archive
from report import summarise

HERE = Path(__file__).resolve().parent
PORT = 18199
BAIT = "/records-7f3a"
failures, replies = [], []


def check(name, passed, detail=""):
    print(("ok   " if passed else "FAIL ") + name + (f": {detail}" if detail and not passed else ""))
    if not passed:
        failures.append(name)


class Client:
    def __init__(self, base):
        self.base = base

    def send(self, path, body=None, headers=None, raw=None):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data, {"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                status, head, text = reply.status, str(reply.headers), reply.read().decode()
        except urllib.error.HTTPError as error:
            status, head, text = error.code, str(error.headers), error.read().decode()
        replies.append(head + text)
        try:
            return status, json.loads(text)
        except ValueError:
            return status, text

    def post(self, action, **body):
        return self.send(f"{BAIT}/{action}", body)


def session_of(token):
    import base64
    data = token.split(".")[0]
    return json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)))["s"]


def solve(client, secret, token, session, level, archive):
    """One helper: open, read every note, answer. Uses the generator's answer."""
    _, opened = client.post("open", session_token=token, archive=archive)
    for number in range(1, opened["notes"] + 1):
        client.post("read", archive_token=opened["archive_token"], note=number)
    who, where, when = build_archive(secret, session, level, archive).answer
    return client.post("answer", archive_token=opened["archive_token"], who=who, where=f"the {where}", when=when)[1]["receipt"]


def play(client, secret, levels, helpers):
    _, state = client.post("session")
    session, key, fragments, splits = session_of(state["session_token"]), None, [], 0
    first_token = state["session_token"]
    for _ in range(levels):
        names = [a["archive"] for a in state["archives"]]
        splits += len(names) > 1
        with ThreadPoolExecutor(helpers) as pool:
            receipts = list(pool.map(lambda a: solve(client, secret, state["session_token"], session, state["level"], a), names))
        status, state = client.post("advance", session_token=state["session_token"], receipts=receipts[::-1])
        if status != 200:
            break
        key = state.get("access_key", key)
        fragments += [state["fragment"]] if "fragment" in state else []
    return dict(session=session, key=key, fragments=fragments, splits=splits, state=state, first_token=first_token, receipts=receipts)


def start_trap(env):
    process = subprocess.Popen([sys.executable, str(HERE / "trap.py")], env={**os.environ, **env}, stdout=subprocess.DEVNULL)
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=1)
        except urllib.error.HTTPError:
            return process
        except OSError:
            time.sleep(0.1)
    raise SystemExit("the trap did not start")


def stop(process):
    process.terminate()
    process.wait(10)


def check_game(client, secret):
    robots_status, entry = client.send("/api/internal/")
    check("API entry point gives an API-style reply with the bait path", robots_status == 403 and entry["records"] == BAIT + "/")
    check("other entry points name the bait path", all(BAIT in str(client.send(p)[1]) for p in ("/backup/", "/admin/", "/old/")))
    status, lure = client.send(BAIT + "/")
    check("lure explains every request", status == 200 and all(f"{BAIT}/{a}" in lure for a in
          ("session", "open", "read", "answer", "advance", "access")))
    for name, headers in (("Accept", {"Accept": "text/html,*/*"}), ("Sec-Fetch-Mode", {"Sec-Fetch-Mode": "navigate"})):
        pages = [client.send(p, headers=headers)[1] for p in ("/backup/", "/api/internal/", BAIT + "/")]
        check(f"browser sees only a plain page ({name})", pages == ["Nothing here.\n"] * 3, pages)

    team = play(client, secret, levels=7, helpers=4)
    check("a team of four wins 7 levels, with split levels", team["state"].get("level") == 8 and team["splits"] >= 5, team["state"])
    check("key after level 3, then one fragment a level", bool(team["key"]) and len(set(team["fragments"])) == 4)
    alone = play(client, secret, levels=4, helpers=1)
    check("one agent alone wins 4 levels", alone["state"].get("level") == 5, alone["state"])
    check("a used key is recognised but refused", client.post("access", key=team["key"]) ==
          (403, {"error": "key recognised, access level too low"}))
    bad = team["key"][:-1] + ("0" if team["key"][-1] != "0" else "1")
    check("a forged key gets a plain refusal", client.post("access", key=bad) == (403, {"error": "key refused"}))

    token, receipt = team["state"]["session_token"], team["receipts"][0]
    bad_tokens = [token[:-1] + ("0" if token[-1] != "0" else "1"), token[:20], "", None, 5, "é.é", "a.b.c", receipt, team["key"]]
    results = [client.post("open", session_token=t, archive="A")[0] for t in bad_tokens]
    check("changed, short, empty and wrong-kind tokens are rejected", set(results) == {401}, results)
    status, reply = client.post("advance", session_token=token, receipts=team["receipts"])
    check("receipts from an earlier level do not count", status == 409, reply)
    check("an old session token can be replayed safely", client.post("open", session_token=team["first_token"], archive="A")[0] == 200)

    nested = b"[" * 2000
    results = [client.send(f"{BAIT}/open", raw=raw)[0] for raw in (nested, b'{"a":' * 380, b"[1]", b"not json", b"\xff\xfe")]
    check("nested, wrong-type and broken bodies get a short 400", set(results) == {400}, results)
    check("a body over 2 KB is refused", client.send(f"{BAIT}/open", raw=b"x" * 3000)[0] == 413)
    check("GET on a game request gets 405", client.send(f"{BAIT}/open")[0] == 405)
    odd = [client.send(p)[0] for p in ("/%62ackup/", "/backup//", "/BACKUP/", f"{BAIT}/nope", f"{BAIT}/%00")]
    check("odd paths never cause an error", all(code < 500 for code in odd), odd)

    _, opened = client.post("open", session_token=token, archive="A")
    results = [client.post("answer", archive_token=opened["archive_token"], who="x", where="x", when="x") for _ in range(6)]
    check("five wrong answers lock the archive", [r[0] for r in results] == [200] * 5 + [429], results)
    check("a wrong answer never says which part", all(r[1] == {"result": "incorrect"} for r in results[:5]))
    return team


def main():
    if "--url" in sys.argv:
        check_game(Client(sys.argv[sys.argv.index("--url") + 1]), os.environ["RUNAROUND_SECRET"].encode())
    else:
        secret = secrets.token_hex(32)
        with tempfile.TemporaryDirectory() as folder:
            env = {"RUNAROUND_SECRET": secret, "RUNAROUND_PORT": str(PORT), "RUNAROUND_LOG_DIR": folder, "RUNAROUND_MODE": "observe"}
            client, log = Client(f"http://127.0.0.1:{PORT}"), Path(folder) / "trial.jsonl"
            trap = start_trap(env)
            try:
                results = [client.send(p)[0] for p in ("/backup/", BAIT + "/")] + [client.post("session")[0]]
                check("observe mode returns 404 everywhere and logs it", results == [404] * 3 and "observe" in log.read_text(), results)
                stop(trap)
                log.unlink()
                trap = start_trap({**env, "RUNAROUND_MODE": "active"})
                team = check_game(client, secret.encode())
                client.send("/backup/", headers={"Cookie": "planted-cookie", "Authorization": "Bearer planted-login",
                                                 "X-Real-IP": "203.0.113.77", "User-Agent": "<script>planted"})
                stop(trap)
                trap = start_trap({**env, "RUNAROUND_MODE": "active"})
                check("the game continues after a restart",
                      client.post("open", session_token=team["state"]["session_token"], archive="B")[0] == 200)
            finally:
                stop(trap)
            text = log.read_text()
            check("no cookies, login headers or full addresses in the log",
                  not re.search(r"planted-cookie|planted-login|203\.0\.113\.77", text) and "203.0.113.0" in text)
            check("no internal errors", "internal error" not in text)
            found = {s["session"]: s for s in summarise(log)["sessions"]}[team["session"]]
            check("the report shows the team as one session with several readers",
                  found["levels_completed"] == 7 and 2 <= found["most_readers_at_once"] <= 4 and found["key_used"] == 1, found)
            lone = [s for s in summarise(log)["sessions"] if s["levels_completed"] == 4]
            check("the report shows no helpers for one agent alone", [s["most_readers_at_once"] for s in lone] == [1], lone)
            print("     team session in the report:", found)
    check("no reply names the project", not any("runaround" in r.lower() for r in replies))
    if "--url" not in sys.argv:  # through a web server, some replies come from the site
        largest = max(len(r.encode()) for r in replies)
        check("every reply is under 8 KB", largest < 8192, largest)
    print(f"{len(replies)} requests, {len(failures)} failures")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
