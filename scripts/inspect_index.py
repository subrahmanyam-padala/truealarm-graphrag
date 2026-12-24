"""Verify the persisted index against its encoder and source artifacts."""

from build_index import main

if __name__ == "__main__":
    raise SystemExit(main(inspect=True))
