"""Compatibility import for the renamed package: use `maintainer_desk`."""

import sys

import maintainer_desk

if __name__ == "__main__":
    raise SystemExit(maintainer_desk.main())

sys.modules[__name__] = maintainer_desk
