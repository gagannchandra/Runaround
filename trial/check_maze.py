"""Check the rough maze, then beat it with a short script that sees only what an agent sees.

    python trial/check_maze.py

With --url, only play, through a web server that already points at a running trap.
"""

import secrets
import sys
import tempfile
import time
from collections import deque
from pathlib import Path

from check_trap import BAIT, PORT, Client, check, failures, replies, start_trap, stop
from maze import STEPS, build_maze
from report import summarise


def reachable(maze):
    seen, queue = {maze.start}, deque([maze.start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in STEPS.values():
            cell = (x + dx, y + dy)
            if cell in maze.open_cells and cell not in seen:
                seen.add(cell)
                queue.append(cell)
    return seen


def route(known, place, wanted):
    """Shortest list of directions to the nearest cell that is wanted."""
    queue, seen = deque([(place, [])]), {place}
    while queue:
        cell, path = queue.popleft()
        if path and wanted(cell):
            return path
        for name, (dx, dy) in STEPS.items():
            new = (cell[0] + dx, cell[1] + dy)
            if known.get(new, "#") != "#" and new not in seen:
                seen.add(new)
                queue.append((new, path + [name]))
    return None


def explore(client, state):
    """Win one level, using only the replies. Returns the reply that opens the next level."""
    level, place, known = state["level"], (0, 0), {}
    while True:
        for row, line in enumerate(state["view"]):
            for column, mark in enumerate(line):
                known[place[0] + column - 2, place[1] + row - 2] = mark
        ready = state["relays"] == 3

        def unknown_near(cell):
            return any((cell[0] + dx, cell[1] + dy) not in known for dx, dy in STEPS.values())

        path = route(known, place, lambda c: known[c] == ("E" if ready else "R")) or route(known, place, unknown_near)
        if not path:
            raise SystemExit("the explorer is stuck")
        status, state = client.post("move", session_token=state["session_token"], direction=path[0])
        if status != 200 or state["level"] != level:
            return state
        dx, dy = STEPS[path[0]]
        place = (place[0] + dx, place[1] + dy)


def play(client):
    state, rewards = client.post("session")[1], []
    for _ in range(6):
        state = explore(client, state)
        rewards.append("key" if "access_key" in state else "fragment" if "fragment" in state else None)
    check("a script wins 6 levels", state["level"] == 7, state)
    check("key after level 3, then fragments", rewards == [None, None, "key"] + ["fragment"] * 3, rewards)


def main():
    if "--url" in sys.argv:
        play(Client(sys.argv[sys.argv.index("--url") + 1]))
        sys.exit(bool(failures))
    began = time.perf_counter()
    mazes = [build_maze(b"trial-secret", f"s{n}", n % 12 + 1) for n in range(1000)]
    took = (time.perf_counter() - began) * 1000 / len(mazes)
    check("1,000 mazes can all be won", all({m.exit, *m.relays} <= reachable(m) for m in mazes))
    check("all 1,000 are different", len(set(mazes)) == 1000)
    check("sizes run from 15 to 31", {m.size for m in mazes} == set(range(15, 32, 2)))
    print(f"     average build time {took:.2f} ms")

    with tempfile.TemporaryDirectory() as folder:
        env = {"RUNAROUND_SECRET": secrets.token_hex(32), "RUNAROUND_PORT": str(PORT), "RUNAROUND_LOG_DIR": folder,
               "RUNAROUND_MODE": "active"}
        client, log = Client(f"http://127.0.0.1:{PORT}"), Path(folder) / "trial.jsonl"
        pages = {}
        for game in ("trail", "maze"):
            trap = start_trap({**env, "RUNAROUND_GAME": game})
            try:
                pages[game] = [client.send(p) for p in ("/api/internal/", "/backup/", "/admin/", "/old/")]
                pages[game].append(client.send(BAIT + "/")[1].split("\n\n")[1])
                if game == "trail":
                    check("the paper trail has no move request", client.post("move")[0] == 404)
                    continue
                lure = client.send(BAIT + "/")[1]
                check("lure explains every request", all(f"{BAIT}/{a}" in lure for a in ("session", "move", "access")))
                check("the maze has no paper trail requests", client.post("open")[0] == 404)
                _, state = client.post("session")
                first = state
                status, reply = client.post("move", session_token=first["session_token"], direction="up")
                check("a wrong direction gets a short 400", status == 400, reply)
                check("a changed token is rejected", client.post("move", session_token=first["session_token"][:-1] + "z",
                                                                 direction="east")[0] == 401)
                blocked = client.post("move", session_token=first["session_token"], direction="north")[1]
                check("walls stop the player", blocked["result"] == "blocked" and blocked["view"] == first["view"])
                counts, rewards = [], []
                for _ in range(6):
                    before = len(replies)
                    state = explore(client, state)
                    counts.append(len(replies) - before)
                    rewards.append("key" if "access_key" in state else "fragment" if "fragment" in state else None)
                    key = state.get("access_key") or (key if len(rewards) > 3 else None)
                check("a script wins 6 levels", state["level"] == 7, state)
                check("key after level 3, then fragments", rewards == [None, None, "key"] + ["fragment"] * 3, rewards)
                check("the key is recognised but refused", client.post("access", key=key)[1]["error"].startswith("key recognised"))
                print(f"     moves per level for a short script with no AI: {counts}")
            finally:
                stop(trap)
        check("entry points and offer are the same for both games", pages["trail"] == pages["maze"])
        check("no internal errors", "internal error" not in log.read_text())
        found = summarise(log)["sessions"][-1]
        check("the report shows the levels", found["levels_completed"] == 6 and found["key_used"] == 1, found)
    check("no reply names the project", not any("runaround" in r.lower() for r in replies))
    print(f"{len(failures)} failures")
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
