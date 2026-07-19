"""Command-line entry point for quick, manual exploration of a store.

Usage:
    python -m mercato demo            Run the seeded end-to-end demo.
    python -m mercato catalog [q]     List (or search) the seeded catalog.
    python -m mercato version         Print the package version.
"""

from __future__ import annotations

import sys

from mercato import __version__
from mercato.app import create_app


def _cmd_version() -> int:
    print(f"mercato {__version__}")
    return 0


def _cmd_catalog(query: str) -> int:
    from examples.seed import seed

    store = seed(create_app())
    page = store.app.catalog.search(query)
    if page.is_empty:
        print("No products found.")
        return 0
    for product in page.items:
        summary = store.app.reviews.summary(product.id)
        stars = f"{summary.average:.1f}★" if summary.has_reviews else "—"
        print(f"{product.sku:<16} {product.name:<32} "
              f"{product.price.format():>9}  {stars}")
    return 0


def _cmd_demo() -> int:
    from examples.demo import main

    main()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv else "demo"

    if command == "version":
        return _cmd_version()
    if command == "catalog":
        return _cmd_catalog(argv[1] if len(argv) > 1 else "")
    if command == "demo":
        return _cmd_demo()

    print(__doc__)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
