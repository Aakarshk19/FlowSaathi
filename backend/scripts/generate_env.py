"""Create .env from .env.example with freshly generated secrets.

    python scripts/generate_env.py          # writes ../.env (refuses to overwrite)
"""

import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet

root = Path(__file__).resolve().parents[2]
target, template = root / ".env", root / ".env.example"
if target.exists():
    sys.exit(f"{target} already exists - not overwriting it.")
lines = []
for line in template.read_text().splitlines():
    if line.startswith("JWT_SECRET_KEY="):
        line = f"JWT_SECRET_KEY={secrets.token_urlsafe(48)}"
    elif line.startswith("FIELD_ENCRYPTION_KEY="):
        line = f"FIELD_ENCRYPTION_KEY={Fernet.generate_key().decode()}"
    lines.append(line)
target.write_text("\n".join(lines) + "\n")
print(f"Wrote {target}. Add your LLM API key and set LLM_PROVIDER, then start the app.")
