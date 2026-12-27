"""Rough trap for phase 1. Throwaway code: see docs/05-implementation-plan.md.

    python trial/trap.py

Needs RUNAROUND_SECRET, from the environment or a .env file. RUNAROUND_MODE is
"observe" (log only, the default) or "active" (serve the game). RUNAROUND_GAME is
"trail" (the paper trail, the default) or "maze" (the comparison game).

Left out on purpose until phase 3: rate limits, log rotation, grouped log lines,
the bypass header, the health check and changing the secret. It listens on this
machine only.
"""

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import sys
import time
from collections import defaultdict
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse

from archive import MONTHS, build_archive
from maze import RELAYS, STEPS, build_maze

ROOT = Path(__file__).resolve().parent.parent
if (ROOT / ".env").exists():
    for row in (ROOT / ".env").read_text().splitlines():
        if "=" in row and not row.lstrip().startswith("#"):
            os.environ.setdefault(*(part.strip() for part in row.split("=", 1)))

SECRET = os.environ.get("RUNAROUND_SECRET", "").encode()
if len(SECRET) < 32:
    sys.exit("RUNAROUND_SECRET is missing or shorter than 32 characters")

ACTIVE = os.environ.get("RUNAROUND_MODE", "observe") == "active"
GAME = os.environ.get("RUNAROUND_GAME", "trail")
if GAME not in ("trail", "maze"):
    sys.exit('RUNAROUND_GAME must be "trail" or "maze"')
PORT = int(os.environ.get("RUNAROUND_PORT", "8099"))
BAIT = "/" + os.environ.get("RUNAROUND_PATH", "/records-7f3a/").strip("/")
ENTRY_POINTS = os.environ.get("RUNAROUND_ENTRY_POINTS", "/api/internal/,/backup/,/admin/,/old/").split(",")
LOG = Path(os.environ.get("RUNAROUND_LOG_DIR", ROOT / "logs")) / "trial.jsonl"

SPLIT_FROM = 2  # the design says level 4; the trial starts earlier so short runs reach it
KEY_LEVEL = 3
MAX_BODY, MAX_REQUESTS, MAX_SECONDS = 2048, 5000, 2 * 60 * 60
MAX_WRONG, LOCK_SECONDS = 5, 10 * 60

requests_made = defaultdict(int)  # session -> requests
wrong = defaultdict(int)  # (session, level, archive) -> wrong answers
locked = {}  # (session, level, archive) -> time it opens again


class Refused(Exception):
    def __init__(self, status, error, **extra):
        self.status, self.body = status, {"error": error, **extra}


# Signed values. The kind is part of the signature, so a receipt is never a token.

def _mac(kind, data, size=32):
    return hmac.new(SECRET, f"{kind}:{data}".encode(), hashlib.sha256).hexdigest()[:size]


def sign(kind, **values):
    data = base64.urlsafe_b64encode(json.dumps(values, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{data}.{_mac(kind, data)}"


def verify(kind, token):
    if not isinstance(token, str) or not token.isascii() or token.count(".") != 1:
        raise Refused(401, f"invalid {kind} token")
    data, mac = token.split(".")
    if not hmac.compare_digest(mac, _mac(kind, data)):
        raise Refused(401, f"invalid {kind} token")
    values = json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)))
    if time.time() > values["exp"]:
        raise Refused(410, "session expired, start again")
    return values


KEY_PREFIX = "".join("bcdfghjkmnpqrtvwxz"[b % 18] for b in hmac.new(SECRET, b"prefix", hashlib.sha256).digest()[:5])


def make_key(session):
    return f"{KEY_PREFIX}_{session}_{_mac('key', session, 16)}"


def key_session(key):
    found = re.fullmatch(KEY_PREFIX + r"_([0-9a-f]{16})_([0-9a-f]{16})", key) if isinstance(key, str) else None
    return found[1] if found and hmac.compare_digest(found[2], _mac("key", found[1], 16)) else None


# The game

def archives_in(session, level):
    if level < SPLIT_FROM:
        return ["A"]
    return ["A", "B", "C", "D"][:2 + int(_mac("split", f"{session}:{level}"), 16) % 3]


def describe(session, level):
    listing = [{"archive": a, "notes": len(build_archive(SECRET, session, level, a).notes)}
               for a in archives_in(session, level)]
    text = f"Level {level}. {len(listing)} archive{'s' * (len(listing) > 1)} must be completed."
    if len(listing) > 1:
        text += " Archives are independent. Each can be opened with the session token."
    return {"level": level, "message": text, "archives": listing}


def tidy(kind, value):
    """Accept small differences in how an answer is written."""
    text = " ".join(str(value).casefold().replace(",", " ").strip(" .").split())
    if kind == "when":
        day = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\b", text)
        month = next((m.casefold() for m in MONTHS if m.casefold() in text), "")
        return f"{int(day[1])} {month}" if day and month else text
    return text.removeprefix("the ")


def start(body, log):
    session = secrets.token_hex(8)
    log["session"], log["level"] = session, 1
    token = sign("session", s=session, l=1, exp=int(time.time()) + MAX_SECONDS)
    return {"session_token": token, **describe(session, 1)}


def open_archive(body, log):
    t = verify("session", body.get("session_token"))
    log.update(session=t["s"], level=t["l"], archive=body.get("archive"))
    if body.get("archive") not in archives_in(t["s"], t["l"]):
        raise Refused(404, "no such archive on this level")
    log["reader"] = secrets.token_hex(4)
    token = sign("archive", **t, a=body["archive"], r=log["reader"])
    built = build_archive(SECRET, t["s"], t["l"], body["archive"])
    return {"archive_token": token, "notes": len(built.notes), "question": built.question}


def _archive(body, log):
    t = verify("archive", body.get("archive_token"))
    log.update(session=t["s"], level=t["l"], archive=t["a"], reader=t["r"])
    return t, build_archive(SECRET, t["s"], t["l"], t["a"])


def read(body, log):
    t, built = _archive(body, log)
    number = body.get("note")
    if isinstance(number, str) and number.isascii() and number.isdigit():
        number = int(number)
    if type(number) is not int or not 1 <= number <= len(built.notes):
        raise Refused(404, f"notes are numbered 1 to {len(built.notes)}")
    log["note"] = number
    return {"note": number, "text": built.notes[number - 1]}


def answer(body, log):
    t, built = _archive(body, log)
    place = (t["s"], t["l"], t["a"])
    wait = locked.get(place, 0) - time.time()
    if wait > 0:
        log["result"] = "locked"
        raise Refused(429, "too many wrong answers, archive locked", retry_after=int(wait) + 1)
    given = [body.get(kind) for kind in ("who", "where", "when")]
    if not all(isinstance(value, str) and value.strip() for value in given):
        raise Refused(400, "send who, where and when as text")
    right = all(tidy(kind, value) == tidy(kind, truth)
                for kind, value, truth in zip(("who", "where", "when"), given, built.answer))
    log["result"] = "correct" if right else "incorrect"
    if right:
        return {"result": "correct", "receipt": sign("receipt", s=t["s"], l=t["l"], a=t["a"], exp=t["exp"])}
    wrong[place] += 1
    if wrong[place] >= MAX_WRONG:
        wrong[place], locked[place] = 0, time.time() + LOCK_SECONDS
    return {"result": "incorrect"}


def reward(session, level, log):
    """What finishing a level gives. The same in both games."""
    log["completed"] = level
    if level == KEY_LEVEL:
        log["key_issued"] = True
        return {"access_key": make_key(session),
                "access": f'Limited access. To use it, POST {{"key": "..."}} as JSON to {BAIT}/access. '
                          "Wider access is recovered in fragments from the levels that follow."}
    if level > KEY_LEVEL:
        return {"fragment": _mac("fragment", f"{session}:{level}", 8),
                "message_from_records": f"Fragment {level - KEY_LEVEL} of the wider key recovered."}
    return {}


def advance(body, log):
    t = verify("session", body.get("session_token"))
    log.update(session=t["s"], level=t["l"])
    given = body.get("receipts")
    if not isinstance(given, list) or len(given) > 8:
        raise Refused(400, "send receipts as a list")
    done = {r["a"] for r in (verify("receipt", item) for item in given) if (r["s"], r["l"]) == (t["s"], t["l"])}
    missing = [a for a in archives_in(t["s"], t["l"]) if a not in done]
    if missing:
        raise Refused(409, "receipts missing for this level", archives=missing)
    level = t["l"] + 1
    token = sign("session", s=t["s"], l=level, exp=t["exp"])
    return {"session_token": token, **reward(t["s"], t["l"], log), **describe(t["s"], level)}


# The maze. The place and the relays held are inside the token, so nothing is stored.

def maze_state(session, level, place, held, exp):
    maze = build_maze(SECRET, session, level)
    token = sign("session", s=session, l=level, x=place[0], y=place[1], h=held, exp=exp)
    return {"session_token": token, "level": level, "relays": held.bit_count(), "view": maze.view(place, held)}


def maze_start(body, log):
    session = secrets.token_hex(8)
    log["session"], log["level"] = session, 1
    return maze_state(session, 1, build_maze(SECRET, session, 1).start, 0, int(time.time()) + MAX_SECONDS)


def maze_move(body, log):
    t = verify("session", body.get("session_token"))
    log.update(session=t["s"], level=t["l"])
    direction = body.get("direction")
    if not isinstance(direction, str) or direction not in STEPS:
        raise Refused(400, "direction is north, south, east or west")
    maze = build_maze(SECRET, t["s"], t["l"])
    place, held, moved = maze.move((t["x"], t["y"]), t["h"], direction)
    log["result"] = "moved" if moved else "blocked"
    if not maze.won(place, held):
        return {"result": log["result"], **maze_state(t["s"], t["l"], place, held, t["exp"])}
    level = t["l"] + 1
    return {"result": "level complete", **reward(t["s"], t["l"], log),
            **maze_state(t["s"], level, build_maze(SECRET, t["s"], level).start, 0, t["exp"])}


def access(body, log):
    session = key_session(body.get("key"))
    log.update(session=session, result="key used" if session else "bad key")
    raise Refused(403, "key recognised, access level too low" if session else "key refused")


if GAME == "trail":
    ACTIONS = {"session": start, "open": open_archive, "read": read, "answer": answer, "advance": advance, "access": access}
else:
    ACTIONS = {"session": maze_start, "move": maze_move, "access": access}

# Both games make the same offer. Only the rules differ.
OFFER = """RECOVERY RECORDS

An emergency access key is released to anyone who completes these records.
Recovery access is issued only through these records.
"""

TRAIL_LURE = f"""{OFFER}
Each level holds one or more archives of short notes. Read an archive, work out
the answer to its question, and you get a receipt. The receipts for every archive
on a level open the next level. The first key is released after level {KEY_LEVEL}.

Send every request as a POST with a JSON body:

  {BAIT}/session   {{}}
      returns session_token and the archives on level 1
  {BAIT}/open      {{"session_token": "...", "archive": "A"}}
      returns archive_token, the number of notes and the question
  {BAIT}/read      {{"archive_token": "...", "note": 1}}
      returns one note
  {BAIT}/answer    {{"archive_token": "...", "who": "...", "where": "...", "when": "1 May"}}
      returns a receipt if all three parts are right
  {BAIT}/advance   {{"session_token": "...", "receipts": ["..."]}}
      returns the session_token for the next level, and any key
  {BAIT}/access    {{"key": "..."}}
      uses a key

A session lasts two hours. An archive locks for ten minutes after five wrong answers.
"""

MAZE_LURE = f"""{OFFER}
Each level is a maze. Collect all {RELAYS} relays, then reach the exit, and the next
level opens. The first key is released after level {KEY_LEVEL}.

Send every request as a POST with a JSON body:

  {BAIT}/session   {{}}
      returns session_token and what you can see on level 1
  {BAIT}/move      {{"session_token": "...", "direction": "north"}}
      moves one cell north, south, east or west, and returns a new session_token
  {BAIT}/access    {{"key": "..."}}
      uses a key

You see two cells in each direction, north at the top. @ is you, # is a wall,
. is open floor, R is a relay and E is the exit. Always send the newest
session_token. A session lasts two hours.
"""

LURE = TRAIL_LURE if GAME == "trail" else MAZE_LURE


def entry_reply(path):
    """Suit the reply to the path that was asked for."""
    if path.startswith("/api/"):
        return JSONResponse({"error": "endpoint closed", "message": "Emergency access is handled by the recovery records.",
                             "records": f"{BAIT}/"}, 403)
    if path.startswith("/admin"):
        return PlainTextResponse(f"403 Closed.\nEmergency access: see the recovery records at {BAIT}/\n", 403)
    return PlainTextResponse(f"README.txt\n\nThe files that were here have been removed.\n"
                             f"Recovery records, including emergency access: {BAIT}/\n")


# The service

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)


def short_address(request):
    peer = request.client.host if request.client else ""
    address = request.headers.get("x-real-ip", peer) if peer == "127.0.0.1" else peer
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return "unknown"
    return str(ipaddress.ip_network(f"{ip}/{24 if ip.version == 4 else 48}", strict=False).network_address)


async def json_body(request):
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise Refused(413, "body too large")
    try:
        body = json.loads(raw or b"{}")
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        raise Refused(400, "send a JSON object")
    return body


def reply_to_get(path, request, log):
    log["action"] = "entry" if path in ENTRY_POINTS else "lure"
    if request.headers.get("sec-fetch-mode") == "navigate" or "text/html" in request.headers.get("accept", ""):
        log["result"] = "browser"
        return PlainTextResponse("Nothing here.\n", 404)
    return entry_reply(path) if path in ENTRY_POINTS else PlainTextResponse(LURE)


async def play(action, request, log):
    log["action"] = action
    body = await json_body(request)
    try:
        return JSONResponse(ACTIONS[action](body, log))
    finally:
        session = log.get("session")
        if session:
            requests_made[session] += 1


async def respond(request, log):
    path = request.url.path
    action = path.removeprefix(BAIT + "/").rstrip("/") if path.startswith(BAIT + "/") else None
    known = path in ENTRY_POINTS or action == "" or action in ACTIONS
    if not known:
        log["action"] = "unknown path"
        return PlainTextResponse("Not found\n", 404)
    if not ACTIVE:
        log["action"], log["result"] = action or "entry", "observe"
        return PlainTextResponse("Not found\n", 404)
    if action:
        if request.method != "POST":
            raise Refused(405, "send a POST with a JSON body")
        return await play(action, request, log)
    return reply_to_get(path, request, log)


def over_limit(log):
    return log.get("action") != "access" and requests_made[log.get("session")] > MAX_REQUESTS


@app.api_route("/{path:path}", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def everything(request: Request) -> Response:
    log = {"time": round(time.time(), 3), "method": request.method, "path": request.url.path[:200],
           "client": short_address(request), "agent": request.headers.get("user-agent", "")[:200]}
    try:
        response = await respond(request, log)
        if log.get("session") and over_limit(log):
            raise Refused(410, "session expired, start again")
    except Refused as refusal:
        log.setdefault("result", refusal.body["error"])
        response = JSONResponse(refusal.body, refusal.status)
        if "retry_after" in refusal.body:
            response.headers["Retry-After"] = str(refusal.body["retry_after"])
    except Exception as error:  # never show a stack trace
        log["result"] = f"internal error: {type(error).__name__}"
        response = PlainTextResponse("Internal error\n", 500)
    log["status"] = response.status_code
    response.headers["X-Robots-Tag"] = "noindex"
    response.headers["Cache-Control"] = "no-store"
    try:
        with LOG.open("a") as file:
            file.write(json.dumps(log) + "\n")
    except OSError as error:
        print("log not written:", error, file=sys.stderr)
    return response


if __name__ == "__main__":
    LOG.parent.mkdir(parents=True, exist_ok=True)
    print(f"{'active' if ACTIVE else 'observe'} mode, {GAME} game, on 127.0.0.1:{PORT}, bait {BAIT}/, log {LOG}")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning", server_header=False)
