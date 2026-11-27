import argparse
import pathlib
import re

parser = argparse.ArgumentParser()
parser.add_argument("url", help="https://github.com/OWNER/lab14-observability")
parser.add_argument("--branch", default="main")
args = parser.parse_args()
match = re.fullmatch(r"https://github.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?", args.url)
if not match or not re.fullmatch(r"[A-Za-z0-9_./-]+", args.branch):
    parser.error("Use a GitHub repository URL and a valid branch.")
base = "https://github.com/" + match[1] + "/" + match[2] + "/blob/" + args.branch + "/"
path = pathlib.Path(__file__).resolve().parents[1] / "monitoring/rules.yml"
text = path.read_text(encoding="utf-8")
text = re.sub(r'runbook_url: "[^"]*(runbooks/[^"]+)"',
              lambda m: 'runbook_url: "' + base + m[1] + '"', text)
path.write_text(text, encoding="utf-8")
print("Updated all runbook URLs. Reload Prometheus after reviewing the change.")
