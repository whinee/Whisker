"""Whisker root package executable entrypoint."""

import sys

from whisker.cli import main

if __name__ == "__main__":
    sys.exit(main())
