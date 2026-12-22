# ModHub 5.0: Beta Massive

ModHub rebuilt in Rust. This is a test version: the normal ModHub is `modhub.py`.

It keeps its own copy of your library in `~/.modhub-beta-massive`, so your normal library isn't changed.
Installing from it does write into your real launchers, the same as the normal ModHub.

- `src/`: the app
- `ui/`: the page it shows
- `parity/`: runs the Python and Rust versions side by side and compares every answer and file

    cargo run
    python3 parity/rules.py && cargo test
    cargo build && python3 parity/compare.py
    python3 parity/features.py     # the parts that are new in 5.0
    python3 parity/page.py         # clicks through the page (needs Playwright)
    python3 parity/safety.py       # nothing of the player's is lost, and installs are never left half done
