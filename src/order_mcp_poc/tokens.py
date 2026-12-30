"""Issue a demo token: ``python -m order_mcp_poc.tokens alice``.

There is no login endpoint on purpose: this CLI plays the identity provider.
"""

import argparse
import sys

from pydantic import ValidationError

from order_mcp_poc.auth import JwtCodec
from order_mcp_poc.config import Settings


def main(argv: list[str] | None = None) -> int:
    """Print a bearer token for ``user``. Returns a process exit code."""
    parser = argparse.ArgumentParser(description="Issue a demo JWT for the order POC.")
    parser.add_argument("user", help="user id, e.g. alice or bob")
    args = parser.parse_args(argv)
    try:
        token = JwtCodec(Settings()).issue(args.user)
    except ValidationError:
        print(f"invalid user id: {args.user!r}", file=sys.stderr)
        return 2
    print(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
