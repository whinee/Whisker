"""Entry point for ``python -m whisker.backup``."""

import sys

from .governor import main

sys.exit(main())
