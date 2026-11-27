"""Optional stretch: show a firing AppDown suppressed by a 15-minute silence."""
import json
import pathlib
import subprocess
import time
import urllib.request

root = pathlib.Path(__file__).resolve().parents[1]
out = root / "evidence"
out.mkdir(exist_ok=True)


def command(*args):
    return subprocess.check_output(["docker", "compose", *args], cwd=root, text=True)


def api(url):
    return json.load(urllib.request.urlopen(url, timeout=10))


def save(name, data):
    (out / name).write_text(json.dumps(data, indent=2), encoding="utf-8")


silence = command("exec", "-T", "alertmanager", "amtool", "--alertmanager.url=http://localhost:9093",
                  "silence", "add", "alertname=AppDown", "--duration=15m",
                  "--comment=planned restart", "--author=local-student").strip()
print("Created silence", silence, flush=True)
try:
    command("stop", "lab14-app")
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        prom = api("http://127.0.0.1:9090/api/v1/alerts")
        am = api("http://127.0.0.1:9093/api/v2/alerts")
        firing = any(a["labels"]["alertname"] == "AppDown" and a["state"] == "firing"
                     for a in prom["data"]["alerts"])
        silenced = any(a["labels"]["alertname"] == "AppDown" and silence in a["status"]["silencedBy"] for a in am)
        if firing and silenced:
            save("22-stretch-prometheus.json", prom)
            save("23-stretch-alertmanager.json", am)
            save("24-stretch-silence.json", api("http://127.0.0.1:9093/api/v2/silence/" + silence))
            print("AppDown firing in Prometheus and silenced in Alertmanager; holding 15s for screenshot.", flush=True)
            time.sleep(15)
            break
        time.sleep(2)
    else:
        raise TimeoutError("Silenced AppDown was not observed")
finally:
    command("start", "lab14-app")
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            healthy = not any(a["labels"]["alertname"] == "AppDown" for a in api("http://127.0.0.1:9090/api/v1/alerts")["data"]["alerts"])
            if healthy:
                break
        except OSError:
            pass
        time.sleep(2)
    command("exec", "-T", "alertmanager", "amtool", "--alertmanager.url=http://localhost:9093", "silence", "expire", silence)
    print("App restarted and silence expired.", flush=True)
