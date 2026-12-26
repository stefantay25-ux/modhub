# The ModHub app

One small program: a local server in Rust, and the page it shows in its own window.

- `src/`: the app
- `ui/`: the page
- `packaging/`: `build.py` makes the download for the computer it runs on. `modhub.py` is ModHub 4.9.13, the version that moves people from the old Python app to this one.
- `parity/`: the tests

```
cargo run                       # try it
cargo test
cargo build && python3 parity/compare.py    # every answer and file, next to the old Python version
python3 parity/features.py      # what's new in 5.0
python3 parity/safety.py        # nothing of the player's is lost, and installs are never left half done
python3 parity/page.py          # clicks through the page (needs Playwright)
python3 parity/real.py launchers    # the real Modrinth, every launcher
python3 parity/upgrade.py ...   # the move from the published 4.9.12
```
