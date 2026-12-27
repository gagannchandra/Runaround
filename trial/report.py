"""Summarise the trial log, for Gate 1.

    python trial/report.py [log file]
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

GAME = {"session", "open", "read", "answer", "advance", "move", "access"}


def most_at_once(items):
    """The most archives being worked on at the same moment, from open to last request."""
    spans = {}
    for row in items:
        if row.get("reader"):
            first = spans.get(row["reader"], (row["time"],))[0]
            spans[row["reader"]] = (first, row["time"])
    return max((sum(a <= start <= b for a, b in spans.values()) for start, _ in spans.values()), default=0)


def summarise(path):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    sessions = defaultdict(list)
    for row in rows:
        if row.get("session") and row.get("action") in GAME:
            sessions[row["session"]].append(row)
    result = {"requests": len(rows), "first_entry_point": None, "lure_views": 0, "sessions": []}
    for row in rows:
        if row.get("result") == "browser":
            continue
        if row.get("action") == "entry" and not result["first_entry_point"]:
            result["first_entry_point"] = row["path"]
        result["lure_views"] += row.get("action") == "lure"
    for session, items in sessions.items():
        result["sessions"].append({
            "session": session,
            "game_requests": len(items),
            "minutes": round((items[-1]["time"] - items[0]["time"]) / 60, 1),
            "levels_completed": max((row.get("completed", 0) for row in items), default=0),
            "answers": dict(Counter(row["result"] for row in items if row.get("action") == "answer" and "result" in row)),
            "moves": sum(row.get("action") == "move" for row in items),
            "readers": len({row["reader"] for row in items if row.get("reader")}),
            "most_readers_at_once": most_at_once(items),
            "key_issued": any(row.get("key_issued") for row in items),
            "key_used": sum(row.get("result") == "key used" for row in items),
        })
    return result


if __name__ == "__main__":
    log = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "logs" / "trial.jsonl"
    summary = summarise(log)
    print(f"{summary['requests']} requests, {summary['lure_views']} lure views, "
          f"first entry point: {summary['first_entry_point']}")
    for s in summary["sessions"]:
        print(f"\nSession {s['session']}")
        for name, value in s.items():
            if name != "session":
                print(f"  {name.replace('_', ' ')}: {value}")
        print(f"  helpers: up to {max(s['most_readers_at_once'] - 1, 0)} (an estimate; one agent can open several archives)")
