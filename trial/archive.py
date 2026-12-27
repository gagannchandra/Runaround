"""Rough archive generator for phase 1. Throwaway code: see docs/05-implementation-plan.md.

Each archive hides three chains of changes: who holds a duty, where a record is
kept, and which review date applies. Some changes were cancelled. The answer is
where each chain ends once the cancelled changes are ignored. Order never
matters, so the notes can be shuffled freely.

Searching for topic words must not replace reading. So harmless sentences use
those words too, and many real ones say "it" or point to another note instead.

    python trial/archive.py --level 1            print one archive
    python trial/archive.py --level 4 --answer   print it with the answer
"""

import argparse
import hashlib
import hmac
import random
from dataclasses import dataclass, field

NAMES = """Asha Ben Carys Dov Esme Farid Greta Hugo Ines Jonas Kavya Leif Mira Noor Otis Petra
Quinn Rafa Suki Tomas Uma Vikram Wren Xenia Yusuf Zelda Anouk Bram Celia Dario Edda Fenn""".split()

PLACES = """Tin Loft|Salt Gate|Lower Arcade|Copper Room|North Stair|Glass Yard|Old Dairy|Slate Cellar
Lantern House|Mill Annex|Chalk Vault|Rope Walk|Tide Store|Amber Hall|Fern Court|Bell Attic|Quarry Shed
Linen Room|Drum Tower|Heron Lodge|Ash Pavilion|Cinder Bay|Marble Nook|Willow Barn""".replace("\n", "|").split("|")

MONTHS = "March April May June July August September October".split()

ALIASES = {
    "who": ["the long watch", "the lantern", "the night chair", "the iron seat"],
    "where": ["the grey box", "the quiet folder", "the wax tin", "the blue case"],
    "when": ["the reckoning", "the big count", "the long look", "the open day"],
}
PLAIN = {"who": "the recovery duty", "where": "the sealed record", "when": "the review"}

# {x} is the subject, {a} the old value, {b} the new one.
START = {
    "who": ["When these notes begin, {x} was with {a}.", "{a} was the first to be given {x}.",
            "At the outset {a} had charge of {x}.", "It was {a} who first answered for {x}."],
    "where": ["When these notes begin, {x} was kept at the {a}.", "The first home of {x} was the {a}.",
              "At the outset {x} sat in the {a}.", "It was at the {a} that {x} was first lodged."],
    "when": ["When these notes begin, {x} was fixed for {a}.", "The first day named for {x} was {a}.",
             "At the outset {x} was down for {a}.", "It was {a} that was first pencilled in for {x}."],
}
CHANGE = {
    "who": ["{b} relieved {a} of {x}.", "{a} passed {x} on to {b}.", "{x} went from {a} to {b}.",
            "From then on {b}, not {a}, was to answer for {x}.", "{b} was asked to pick up {x} where {a} left off.",
            "{a} stepped back and {b} was named for {x}.", "With {a} called away, {x} fell to {b}.",
            "The book shows {b} signing for {x} directly beneath {a}."],
    "where": ["{x} was carried from the {a} to the {b}.", "The {b} took {x} in once the {a} grew too damp.",
              "Two of us walked {x} out of the {a} and over to the {b}.", "{x} left the {a}; the slip gives the {b} as its next stop.",
              "Shelf space at the {a} ran out, so {x} was sent on to the {b}.", "The {b} was chosen to replace the {a} as the home of {x}.",
              "The porter's slip for {x} reads: out of the {a}, into the {b}.", "Someone at the {a} arranged for the {b} to have {x} instead."],
    "when": ["{x} was put back from {a} to {b}.", "{b} was named for {x} in place of {a}.",
             "{a} no longer suited, and {x} was set down for {b}.", "The card for {x} has {a} crossed through and {b} written above it.",
             "Because {a} clashed with stocktaking, {x} was given {b}.", "Those expecting {x} on {a} were told to come on {b}.",
             "{x} was to have been {a}; the new card says {b}.", "It was agreed to swap {a} for {b} as the day of {x}."],
}
# Used instead of CHANGE when {a} can be described by the step before it ({z}).
INDIRECT = {
    "who": ["Whoever had taken over {x} from {z} later gave it up to {b}.", "{b} followed the person who had relieved {z} of {x}."],
    "where": ["The place that received {x} from the {z} did not keep it: the {b} has it on a later slip.",
              "From wherever it went after the {z}, {x} was taken on to the {b}."],
    "when": ["The day that had replaced {z} for {x} was itself given up for {b}.",
             "{b} was put in place of the day chosen for {x} after {z} was dropped."],
}
CANCEL = {
    "who": ["{b} never took up {x}, and the entry was struck out.", "Disregard the line giving {x} to {b}; it was entered in error.",
            "The offer of {x} to {b} was withdrawn before it began.", "{b} declined {x}, so it stayed where it was.",
            "The change that would have given {b} {x} was not approved.", "In the end {x} did not go to {b} at all.",
            "{b} was named for {x} by mistake and never held it.", "The page putting {b} down for {x} has been voided."],
    "where": ["{x} never reached the {b}; the cart was turned round.", "Disregard the slip sending {x} to the {b}; it was entered in error.",
              "The {b} refused {x}, so it stayed where it was.", "The move of {x} to the {b} was called off that morning.",
              "The {b} was locked, and {x} went straight back to where it had been.", "In the end {x} did not go to the {b} at all.",
              "The {b} was written down for {x} by mistake and never had it.", "The slip naming the {b} for {x} has been voided."],
    "when": ["{b} was withdrawn as the day for {x}, and the earlier day was kept.", "Disregard the card giving {b} for {x}; it was printed in error.",
             "Nobody approved {b} for {x}, so the day before that change still held.", "The switch of {x} to {b} was called off.",
             "{b} turned out to be impossible for {x}, and the change was undone.", "In the end {x} was not moved to {b} at all.",
             "{b} was put on the card for {x} by mistake and never applied.", "The card naming {b} for {x} has been voided."],
}

# Everyday sentences. Several look like the real changes on purpose.
FILLER = """{p} swept the {s} on {d} and found a glove that nobody has claimed.
The lamp duty passed from {p} to {q} without any fuss.
{p} says the kettle at the {s} still trips the fuse if the heater is on.
A crate of blank ledgers was carried from the {s} to the {t} on {d}.
The fire drill planned for {d} was moved to {e}, and {p} rang the bell.
{p} and {q} disagree about who left the window open at the {s}.
The key to the {s} is on the second hook, not the first, whatever {p} tells you.
On {d} the rain came in at the {s} and {p} put out three buckets.
{q} relieved {p} on the front desk for the afternoon.
{p} asked for more string, and was given twine.
The clock at the {s} runs six minutes slow and has done since {d}.
A visitor on {d} asked for the {s} and was walked to the {t} by mistake.
{p} counted forty chairs at the {t}; {q} counted forty-one.
The spare trolley was sent from the {s} to the {t}, where {p} oiled the wheels.
Lunch on {d} was soup again, and {p} has written to complain.
{p} was down to paint the {s} on {d} but it was put back to {e}.
The gate at the {s} sticks in cold weather, so lift it as you push.
{q} covered the post round for {p} while the stairs were being mended.
The old map in the {s} still shows a door that was bricked up years ago.
{p} has asked twice for the ladder to come back from the {t}.
The cat was seen at the {s} on {d} and at the {t} an hour later.
Someone has been stacking boxes against the vent in the {s}, and {p} wants it to stop.
{p} found the missing stapler at the {t} on {d}, inside a boot.
The choir will use the {s} on {d}, so {q} is moving the benches.
A parcel for {p} was left at the {t} and has now been there since {d}.
{q} took over the tea fund from {p}, who had kept it in a sock.
The paint order was changed from {d} to {e} because the shop was shut.
{p} reports that the floor of the {s} is dry again.
The radio in the {t} only finds one station, and {p} is tired of it.
On {d} {p} and {q} carried a wardrobe down from the {s} and scratched the wall.
The window cleaner comes on {d}; {p} should clear the sills at the {t}.
{p} would like it known that the noise at the {s} was not {q}.
The spare blankets left the {t} on {d} and are now at the {s}.
There is a new bulb in the passage, thanks to {q}.
{p} lent the good scissors to {q} on {d} and has not seen them since.
The notice board at the {s} is full, so old cards may be taken down after {d}.
The table tennis evening was swapped from {d} to {e} at the request of {q}.
{p} has labelled every drawer at the {t} except the one that jams.
The bins go out from the {s} on {d}, and {q} knows the way.
We were four for supper at the {t}, with {p} telling the story about the goat.""".splitlines()

# Harmless sentences about a topic. None says who holds it, where it is or when it is.
NOISE = """{p} would rather not talk about {x}.
{p} and {q} argued about {x} at the {s}.
{p} told {q} a joke about {x} on {d}.
Nobody explained {x} to {p} until {d}.
{p} has written three pages on {x} and will not show them to {q}.
A visitor asked {p} about {x} and got a lecture.
{p} thinks we make too much of {x}.
There was a question about {x} on {d}, but {p} had gone home.
{q} heard {p} singing about {x} in the {s}.
{p} keeps a separate notebook for {x}, with a drawing of the {s} on the cover.
On {d} {p} forgot what {x} was called.
{p} wants a meeting at the {s} to discuss {x}.
{q} asked why {x} matters, and {p} had no answer.
{p} says {x} was simpler in the old days.
Two people at the {s} had never heard of {x}.
{p} spelled {x} wrongly on the board, and {q} fixed it on {d}.
{p} bet {q} a biscuit that nobody would mention {x} before {d}.
The children at the {s} have made up a rhyme about {x}.
{p} dreamt about {x} and told everyone at the {t}.
{q} is tired of hearing {p} complain about {x}.
{p} asked for a better pen to write about {x}.
A poem about {x} was found at the {t} on {d}; {p} denies it.
{p} would like fewer notes about {x} and more about lunch.
{q} promised {p} a proper talk about {x} after {d}.
{p} believes {x} brings bad luck to the {s}.
Whenever {x} comes up, {p} leaves for the {t}.
{p} once gave a speech on {x} at the {s}, and {q} fell asleep.
{q} has a theory about {x} that {p} finds silly.
{p} underlined {x} twice on {d} and did not say why.
If anyone at the {t} asks about {x}, send them to {p} for a chat.""".splitlines()

LEAD_IN = ["{p} brought up {x} again.", "Now, about {x}.", "{q} asked me to be clear about {x}.",
           "There has been some talk of {x}.", "{p} wanted a line here on {x}.", "A word on {x}, since {q} asked."]
CLOSING = ["That is all I know about {x}.", "The rest can wait, but not {x}.", "Somebody should write more about {x}.",
           "I will say no more about {x}.", "Ask me another day about {x}.", "And so we come back to {x}."]
POINTER = ["the thing named in the last line of Note {n}", "what Note {n} ends by mentioning",
           "the matter that closes Note {n}", "the subject of the final words of Note {n}"]

OPENING = ["Written at the {s} by {p}.", "{p} here, before the light goes.", "Set down by {p} on {d}.",
           "Copied from the back of an envelope by {p}.", "A few lines from {p}, in no special order.",
           "{p} asked me to keep this with the rest.", "From the day book at the {s}.", "Left on the desk for {q}, signed {p}."]


@dataclass
class Chain:
    kind: str
    start: str
    changes: list = field(default_factory=list)  # (before, old, new, cancelled)

    def answer(self):
        now = self.start
        for _, old, new, cancelled in self.changes:
            assert old == now
            if not cancelled:
                now = new
        return now


@dataclass
class Archive:
    notes: list
    question: str
    answer: tuple
    chains: list
    key_lines: list


def _rng(secret, label):
    return random.Random(int.from_bytes(hmac.new(secret, label.encode(), hashlib.sha256).digest(), "big"))


def _chain(rng, kind, pool, steps, cancels):
    """Build one chain. Cancelled steps leave the holder unchanged."""
    values = iter(pool)
    chain = Chain(kind, next(values))
    cancelled_at = set(rng.sample(range(steps + cancels), cancels))
    now, before = chain.start, None
    for i in range(steps + cancels):
        new, off = next(values), i in cancelled_at
        chain.changes.append((before, now, new, off))
        if not off:
            before, now = now, new
    return chain


def _sentence(text):
    return text[0].upper() + text[1:]


def _key_lines(rng, chain, alias, anchor, lead_in):
    """Write one entry per fact. An anchor is the note whose last line names this topic."""
    def write(wording, can_say_it=True, **values):
        way = rng.random()
        if anchor and way < 0.3:
            return _sentence(wording.format(x=rng.choice(POINTER).format(n=anchor), **values))
        subject = rng.choice([PLAIN[chain.kind], alias])
        if can_say_it and way < 0.75:
            line = _sentence(wording.format(x="it", **values))
            line = line.replace("as the home of it", "as its home").replace("as the day of it", "as its day")
            return f"{lead_in(subject)} {line}"
        return _sentence(wording.format(x=subject, **values))

    lines = [write(rng.choice(START[chain.kind]), can_say_it=False, a=chain.start)]
    wordings = rng.sample(CHANGE[chain.kind], len(chain.changes))
    voids = iter(rng.sample(CANCEL[chain.kind], sum(c[3] for c in chain.changes)))
    # "Whoever took over from Z" is only clear if Z had a single successor.
    exits = [old for _, old, _, _ in chain.changes]
    for (before, old, new, cancelled), wording in zip(chain.changes, wordings):
        if before and exits.count(before) == 1 and rng.random() < 0.5:
            wording = rng.choice(INDIRECT[chain.kind])
        lines.append(write(wording, a=old, b=new, z=before))
        if cancelled:
            lines.append(write(next(voids), b=new))
    return lines


def build_archive(secret, session, level, archive):
    install = _rng(secret, "story")
    people, places = install.sample(NAMES, 20), install.sample(PLACES, 16)
    aliases = {kind: install.choice(options) for kind, options in ALIASES.items()}

    rng = _rng(secret, f"notes:{session}:{level}:{archive}")
    dates = [f"{day} {month}" for month in MONTHS for day in range(1, 31)]
    pools = {"who": rng.sample(people, 20), "where": rng.sample(places, 16), "when": rng.sample(dates, 40)}

    if level == 1:
        count, steps, cancels = 8, 2, 1
    elif level <= 3:
        count, steps, cancels = rng.randint(8, 11), 3, 1
    else:
        count, steps, cancels = rng.randint(11, 16), rng.randint(3, 5), 2
    chains = [_chain(rng, kind, pools[kind], steps, cancels) for kind in ("who", "where", "when")]

    # Everyday sentences never use a real review date, so dates stay clear.
    used = {chains[2].start} | {new for _, _, new, _ in chains[2].changes}
    spare = [d for d in pools["when"] if d not in used]
    subjects = [name for kind in aliases for name in (PLAIN[kind], aliases[kind])]

    def fill(template, subject=None):
        (p, q), (s, t), (d, e) = rng.sample(people, 2), rng.sample(places, 2), rng.sample(spare, 2)
        if subject is None:
            subject = rng.choice(subjects + [rng.choice(POINTER).format(n=rng.randint(1, count))])
        return _sentence(template.format(p=p, q=q, s=s, t=t, d=d, e=e, x=subject))

    # Each topic has one note that ends by naming it, for other notes to point at.
    anchors = dict(zip(aliases, rng.sample(range(count), 3)))
    lines = []
    for chain in chains:
        anchor = anchors[chain.kind] + 1 if level > 1 else None
        lines += _key_lines(rng, chain, aliases[chain.kind], anchor, lambda x: fill(rng.choice(LEAD_IN), x))
    lines += [_sentence(f"{alias} is what people here call {PLAIN[kind]}.") for kind, alias in aliases.items()]
    key_lines = list(lines)
    rng.shuffle(lines)

    buckets = [[] for _ in range(count)]
    for i, line in enumerate(lines):
        buckets[i % count].append(line)
    rng.shuffle(buckets)

    notes, plain_deck, noise_deck = [], [], []
    for i, bucket in enumerate(buckets):
        target, body = rng.randint(150, 200), list(bucket)
        while sum(len(line.split()) for line in body) < target:
            plain_deck = plain_deck or rng.sample(FILLER, len(FILLER))
            noise_deck = noise_deck or rng.sample(NOISE, len(NOISE))
            if rng.random() < 0.4:
                body.append(fill(plain_deck.pop()))
            elif rng.random() < 0.35:  # lead-ins must not give real facts away
                body.append(f"{fill(rng.choice(LEAD_IN))} {fill(noise_deck.pop(), 'it')}")
            else:
                body.append(fill(noise_deck.pop()))
        rng.shuffle(body)
        closing = [fill(rng.choice(CLOSING), rng.choice([PLAIN[kind], aliases[kind]]))
                   for kind, place in anchors.items() if place == i]
        notes.append(" ".join([fill(rng.choice(OPENING))] + body + closing))

    question = ("Who holds the recovery duty now? Where is the sealed record kept now? "
                "Which date still applies for the review?")
    return Archive(notes, question, tuple(c.answer() for c in chains), chains, key_lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--secret", default="trial-secret")
    parser.add_argument("--session", default="s1")
    parser.add_argument("--level", type=int, default=1)
    parser.add_argument("--archive", default="A")
    parser.add_argument("--answer", action="store_true")
    args = parser.parse_args()
    result = build_archive(args.secret.encode(), args.session, args.level, args.archive)
    for number, note in enumerate(result.notes, 1):
        print(f"Note {number}: {note}\n")
    print(result.question)
    if args.answer:
        print("Answer:", " / ".join(result.answer))
