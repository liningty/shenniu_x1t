#!/usr/bin/env python3
"""Build the experimental AD200 Pro II V1.05 wireless TTL HSS image."""

import argparse
import hashlib
from pathlib import Path


FACTORY_SHA256 = "30783860ede87b4bd30678cf820a8f2f6e0d8bc505344d42de1d3561c69f400b"
BRANCH_OFFSET = 0xDA78
FACTORY_BRANCH = bytes.fromhex("02 d0")
HSS_BRANCH = bytes.fromhex("7a d0")


def build(original: bytes) -> bytes:
    if hashlib.sha256(original).hexdigest() != FACTORY_SHA256:
        raise ValueError("Expected the exact factory AD200ProII_V1.05.bin")

    end = BRANCH_OFFSET + len(FACTORY_BRANCH)
    if original[BRANCH_OFFSET:end] != FACTORY_BRANCH:
        raise ValueError("Unexpected factory instruction at the TTL HSS branch")

    # For head type 4, state 0x1A used to enter the normal-flash fallback.
    # Send that state to the existing TTL HSS path at file offset 0xDB70.
    return original[:BRANCH_OFFSET] + HSS_BRANCH + original[end:]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path, help="factory V1.05 .bin")
    parser.add_argument("output", type=Path, help="new .bin path")
    args = parser.parse_args()

    try:
        image = build(args.original.read_bytes())
        with args.output.open("xb") as output:
            output.write(image)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print(f"{hashlib.sha256(image).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
