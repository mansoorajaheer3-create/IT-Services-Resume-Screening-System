import json
from pathlib import Path

path = Path(__file__).parent / "recruiter_requirements" / "requirements.json"
data = json.loads(path.read_text(encoding="utf-8"))
keywords = data.get("mandatory_keywords", [])
if not keywords:
    raise SystemExit("ERROR: no mandatory keywords configured")
print("Configuration OK")
print("Job title:", data.get("job_title"))
print("Mandatory keyword count:", len(keywords))
for item in keywords:
    print("-", item)
