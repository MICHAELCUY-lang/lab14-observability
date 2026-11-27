import pathlib
import secrets

root = pathlib.Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists():
    print(".env already exists; kept its current password.")
else:
    target.write_text("GRAFANA_PASSWORD=" + secrets.token_hex(12) + "\n", encoding="utf-8")
    print("Created .env. Read it locally for the Grafana password; do not commit it.")
