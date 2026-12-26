"""Run the Python ModHub's server with its internet pointed at the stand-in."""
import os, sys, urllib.request, threading, time
sys.path.insert(0, os.environ.get("MODHUB_PY") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
real, NET = urllib.request.urlopen, os.environ["MODHUB_TEST_NET"]
def urlopen(r, *a, **k):
    u = r.full_url if isinstance(r, urllib.request.Request) else r
    if u.startswith("https://"):
        n = NET + "/" + u[8:]
        r = urllib.request.Request(n, data=r.data, headers=dict(r.header_items()), method=r.get_method()) if isinstance(r, urllib.request.Request) else n
    return real(r, *a, **k)
urllib.request.urlopen = urlopen
import modhub
modhub.open_path = lambda p: None
modhub.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), modhub.Handler).serve_forever()
