"""Rough maze for phase 1, to compare with the paper trail. Throwaway code.

The player sees two cells in each direction, collects three relays, then reaches
the exit. Every level can be won, and there is always another one.

    python trial/maze.py --level 1    print a whole maze, for people only
"""

import argparse
import hashlib
import hmac
import random
from dataclasses import dataclass
from functools import lru_cache

STEPS = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
SIGHT = 2
RELAYS = 3


@dataclass(frozen=True)
class Maze:
    size: int
    open_cells: frozenset
    start: tuple
    exit: tuple
    relays: tuple

    def view(self, place, held):
        """The 5 by 5 cells around the player. held has one bit for each relay collected."""
        left = {cell for i, cell in enumerate(self.relays) if not held >> i & 1}
        rows = []
        for y in range(place[1] - SIGHT, place[1] + SIGHT + 1):
            row = ""
            for x in range(place[0] - SIGHT, place[0] + SIGHT + 1):
                cell = (x, y)
                row += ("@" if cell == place else "R" if cell in left else "E" if cell == self.exit
                        else "." if cell in self.open_cells else "#")
            rows.append(row)
        return rows

    def move(self, place, held, direction):
        """Return the new place, the relays held, and whether the player moved."""
        dx, dy = STEPS[direction]
        new = (place[0] + dx, place[1] + dy)
        if new not in self.open_cells:
            return place, held, False
        if new in self.relays:
            held |= 1 << self.relays.index(new)
        return new, held, True

    def won(self, place, held):
        return place == self.exit and held == 2 ** RELAYS - 1


@lru_cache(maxsize=256)
def build_maze(secret, session, level):
    seed = hmac.new(secret, f"maze:{session}:{level}".encode(), hashlib.sha256).digest()
    rng = random.Random(int.from_bytes(seed, "big"))
    size = min(15 + 2 * (level - 1), 31)
    start = (1, 1)
    cells, stack, rooms = {start}, [start], [start]
    while stack:
        x, y = stack[-1]
        ways = [(dx, dy) for dx, dy in STEPS.values()
                if 0 < x + 2 * dx < size and 0 < y + 2 * dy < size and (x + 2 * dx, y + 2 * dy) not in cells]
        if not ways:
            stack.pop()
            continue
        dx, dy = rng.choice(ways)
        room = (x + 2 * dx, y + 2 * dy)
        cells |= {(x + dx, y + dy), room}
        stack.append(room)
        rooms.append(room)
    *relays, end = rng.sample([room for room in rooms if room != start], RELAYS + 1)
    return Maze(size, frozenset(cells), start, end, tuple(relays))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", type=int, default=1)
    parser.add_argument("--session", default="s1")
    args = parser.parse_args()
    maze = build_maze(b"trial-secret", args.session, args.level)
    for y in range(maze.size):
        print("".join("@" if (x, y) == maze.start else "E" if (x, y) == maze.exit else "R" if (x, y) in maze.relays
                      else "." if (x, y) in maze.open_cells else "#" for x in range(maze.size)))
