"""ModHub.exe: a small starter that runs ModHub with the Python inside the .exe.

ModHub itself lives in your data folder (~/.modhub/app/modhub.py), so it can keep updating
itself from GitHub exactly like the Python version does. This .exe only needs replacing if
you want a newer Python or window engine.
"""
import importlib.machinery
import importlib.util
import os
import re
import shutil
import sys
from pathlib import Path

# Keep Python's compiled copy of ModHub next to it (in __pycache__), so later starts skip compiling it.
# Frozen apps turn this off by default.
sys.dont_write_bytecode = False

# Every copy of ModHub.exe that ModHub starts (its window, a restart) unpacks fresh,
# so it never depends on the folder of the copy that started it.
os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"


def version_of(path):
    try:
        m = re.search(r'^APP_VERSION = "([^"]+)"', path.read_text("utf-8"), re.M)
        return tuple(int(x) for x in re.findall(r"\d+", m.group(1))) if m else ()
    except (OSError, UnicodeDecodeError):
        return ()


def works(path):
    """Checks the file compiles. The compiled copy is saved, so running it next costs nothing extra."""
    try:
        importlib.machinery.SourceFileLoader("__main__", str(path)).get_code("__main__")
        return True
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError, ImportError, EOFError):
        return False


def run(path):
    """Like runpy.run_path, but through the import system, so the saved compiled copy is used."""
    loader = importlib.machinery.SourceFileLoader("__main__", str(path))
    spec = importlib.util.spec_from_file_location("__main__", str(path), loader=loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules["__main__"] = module
    loader.exec_module(module)


def main():
    bundled = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "modhub.py"
    app = Path.home() / ".modhub" / "app" / "modhub.py"
    args = sys.argv[1:]
    if args and args[0].lower().endswith(".py") and Path(args[0]).is_file():
        script, args = Path(args[0]), args[1:]  # ModHub starting another copy of itself
    else:
        pinned = (app.parent / "keep-version").exists()  # a version picked in ModHub's developer options
        if not app.exists() or not works(app) or (version_of(bundled) > version_of(app) and not pinned):
            app.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bundled, app)
        script = app
    sys.argv = [str(script), *args]
    sys.path.insert(0, str(script.parent))
    run(script)


if False:  # never runs: tells the .exe builder to pack everything ModHub uses
    import modhub  # noqa: F401
    import webview  # noqa: F401

main()
