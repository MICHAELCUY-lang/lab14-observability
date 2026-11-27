import argparse
import time
import urllib.error
import urllib.request

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8000")
parser.add_argument("--interval", type=float, default=0.1)
args = parser.parse_args()
print("Sending requests to /api/orders. Stop with Ctrl+C.", flush=True)
try:
    while True:
        try:
            with urllib.request.urlopen(args.url + "/api/orders", timeout=15) as response:
                response.read()
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(max(0.01, args.interval))
except KeyboardInterrupt:
    print("Traffic stopped.")
