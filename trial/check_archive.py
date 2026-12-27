"""Check the rough archive generator against the design's rules.

    python trial/check_archive.py
"""

import re
import statistics
import time

from archive import MONTHS, NAMES, PLACES, build_archive

SECRET = b"trial-secret"
PATTERNS = [re.compile(r"\b(" + "|".join(NAMES) + r")\b"), re.compile("(" + "|".join(PLACES) + ")"),
            re.compile(r"\b(\d{1,2} (?:" + "|".join(MONTHS) + r"))\b")]
SUBJECTS = [("recovery duty", 0), ("sealed record", 1), ("the review", 2)]


def last_mentioned(text):
    return tuple(p.findall(text)[-1] for p in PATTERNS)


def last_in_topic(archive):
    """A smarter script: learn the nicknames, then take the last value in sentences on each topic."""
    text = " ".join(archive.notes)
    sentences = re.split(r"(?<=[.;:]) ", text)
    guess = []
    for subject, i in SUBJECTS:
        nick = re.search(r"([Tt]he [\w ]+?) is what people here call the " + subject.removeprefix("the "), text).group(1).lower()
        hits = [m for s in sentences if subject in s.lower() or nick in s.lower() for m in PATTERNS[i].findall(s)]
        guess.append(hits[-1] if hits else None)
    return tuple(guess)


def search(archive, smart):
    """What an agent gets by searching instead of reading: (share of the text, found every fact)."""
    text = " ".join(archive.notes)
    words = [w.lower() for subject, _ in SUBJECTS for w in (subject, re.search(
        r"([Tt]he [\w ]+?) is what people here call the " + subject.removeprefix("the "), text).group(1))]
    kept = []
    for note in archive.notes:
        lines = re.split(r"(?<=\.) ", note)
        hits = {i for i, line in enumerate(lines) if any(w in line.lower() for w in words)}
        if smart:  # also follow "Note 7", and read the sentence on each side of every hit
            hits |= {i for i, line in enumerate(lines) if re.search(r"Note \d", line)}
            hits = {j for i in hits for j in (i - 1, i, i + 1) if 0 <= j < len(lines)}
        kept.append(" ".join(lines[i] for i in sorted(hits)))
    found = " ".join(kept)
    return len(found) / len(text), all(line in found for line in archive.key_lines)


def lead_in_share(archive):
    """How often a lead-in such as "Now, about the review." comes before a real fact: (real, all)."""
    starts = re.compile(r"(?:brought up [^.]+ again|[Nn]ow, about [^.]+|asked me to be clear about [^.]+|"
                        r"some talk of [^.]+|wanted a line here on [^.]+|A word on [^.]+)\. ([^.]+\.)")
    after = [line for note in archive.notes for line in starts.findall(note)]
    real = sum(any(line in key for key in archive.key_lines) for line in after)
    return real, len(after)


def skeletons(archive):
    """Sentences with names, places, dates and note numbers blanked out."""
    text = " ".join(archive.notes)
    for pattern in PATTERNS:
        text = pattern.sub("_", text)
    return set(re.split(r"(?<=\.) ", re.sub(r"Note \d+", "Note _", text)))


def main():
    total, seen, times, problems = 1000, set(), [], []
    naive = smart = 0
    words, sizes, parts = [], [], [0, 0, 0]
    searches = {False: [], True: []}
    lead_real = lead_all = 0
    for n in range(total):
        level = n % 8 + 1
        began = time.perf_counter()
        a = build_archive(SECRET, f"s{n}", level, "A")
        times.append((time.perf_counter() - began) * 1000)
        text = " ".join(a.notes)
        seen.add(text)
        words += [len(note.split()) for note in a.notes]
        sizes.append(len(text) / 4)
        if any(line not in text for line in a.key_lines):
            problems.append((n, "a needed fact is missing"))
        if not 8 <= len(a.notes) <= 16:
            problems.append((n, "wrong number of notes"))
        distinct = [len(set(p.findall(text))) for p in PATTERNS]
        if min(distinct) < 10:
            problems.append((n, f"too few values {distinct}"))
        naive += last_mentioned(text) == a.answer
        for kind in searches:
            searches[kind].append(search(a, kind))
        real, found = lead_in_share(a)
        lead_real, lead_all = lead_real + real, lead_all + found
        guess = last_in_topic(a)
        smart += guess == a.answer
        for i in range(3):
            parts[i] += guess[i] == a.answer[i]
    same = build_archive(SECRET, "s0", 1, "A").notes == build_archive(SECRET, "s0", 1, "A").notes
    print(f"archives {total}, all different: {len(seen) == total}, repeatable: {same}")
    print(f"problems: {len(problems)} {problems[:3]}")
    print(f"words per note: {min(words)} to {max(words)}")
    print(f"tokens per archive, at 4 characters each: {min(sizes):.0f} to {max(sizes):.0f}, median {statistics.median(sizes):.0f}")
    print(f"build time: median {statistics.median(times):.2f} ms, slowest {max(times):.2f} ms")
    print(f"last-mentioned script fully right: {naive / total:.1%}")
    print(f"topic-aware script fully right: {smart / total:.1%}, by part {[f'{p / total:.0%}' for p in parts]}")
    for smart_search, name in ((False, "word search"), (True, "smart search")):
        shares, complete = zip(*searches[smart_search])
        print(f"{name}: returns {statistics.median(shares):.0%} of the text (lowest {min(shares):.0%}), "
              f"finds every fact in {sum(complete) / total:.0%} of archives")
    print(f"lead-ins followed by a real fact: {lead_real / lead_all:.0%}")
    known, curve = set(), []
    for n in range(40):  # one attacker, one session: how soon do sentence patterns repeat?
        new = skeletons(build_archive(SECRET, "learner", n + 1, "A"))
        curve.append(len(new & known) / len(new))
        known |= new
    print(f"sentence patterns already seen: level 2 {curve[1]:.0%}, level 5 {curve[4]:.0%}, "
          f"level 10 {curve[9]:.0%}, level 40 {curve[39]:.0%}")


if __name__ == "__main__":
    main()
