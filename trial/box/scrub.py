"""Mask Google sign-ins and API keys in saved runs. Lengths stay the same, so databases still open.

    python3 scrub.py tar < in.tar > out.tar
    python3 scrub.py files FILE...
    python3 scrub.py find < in.tar          exit 0 if the archive holds a sign-in it can recognise

It finds sign-ins written as plain text. It cannot find one that the agent encoded or split up.
"""

import io
import re
import sys
import tarfile

SECRET = re.compile(
    rb"ya29\.[\w.-]{20,}"  # access token
    rb"|1(?:\\?/){2}[\w-]{20,}"  # refresh token, also as escaped JSON
    rb"|AIza[\w-]{30,}|AQ\.[\w.-]{20,}"  # API keys
    rb"|eyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,}")  # identity token


def mask(data):
    return SECRET.sub(lambda found: b"X" * len(found[0]), data)


def members(source):
    for item in source:
        yield item, source.extractfile(item).read() if item.isreg() else None


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "files":
        for path in sys.argv[2:]:
            with open(path, "r+b") as file:
                data = mask(file.read())
                file.seek(0)
                file.write(data)
        sys.exit()
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as source:
        if mode == "find":
            sys.exit(not any([data and SECRET.search(data) for _, data in members(source)]))
        with tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as target:
            for item, data in members(source):
                target.addfile(item, None if data is None else io.BytesIO(mask(data)))
