"""
Lege die heruntergeladene JSON-Datei des Service Accounts als
'service_account.json' im Projektordner ab, dann ausführen:

    python3 setup_secrets.py
"""
import json
import pathlib
import sys

json_path = pathlib.Path("service_account.json")
secrets_path = pathlib.Path(".streamlit/secrets.toml")
SPREADSHEET_ID = "14UCqn4zsAxBzjJ6VhWysuyUa88CEx-BaJK2PhwO3Yv8"

if not json_path.exists():
    print("FEHLER: 'service_account.json' nicht gefunden.")
    print("Lade den Key in der Google Cloud Console herunter und lege ihn hier ab.")
    sys.exit(1)

with open(json_path, encoding="utf-8") as f:
    key = json.load(f)

# TOML-multiline-literal-string: echte Zeilenumbrüche, keine Escape-Probleme
private_key = key["private_key"]  # json.load gibt echte \n zurück

toml = f"""[gcp_service_account]
type = "{key['type']}"
project_id = "{key['project_id']}"
private_key_id = "{key['private_key_id']}"
private_key = '''{private_key}'''
client_email = "{key['client_email']}"
client_id = "{key['client_id']}"
auth_uri = "{key['auth_uri']}"
token_uri = "{key['token_uri']}"
auth_provider_x509_cert_url = "{key['auth_provider_x509_cert_url']}"
client_x509_cert_url = "{key['client_x509_cert_url']}"

[sheets]
spreadsheet_id = "{SPREADSHEET_ID}"
"""

secrets_path.write_text(toml, encoding="utf-8")
print(f"✓ {secrets_path} erfolgreich erstellt.")
print(f"  Service Account: {key['client_email']}")
print(f"  Spreadsheet ID:  {SPREADSHEET_ID}")
