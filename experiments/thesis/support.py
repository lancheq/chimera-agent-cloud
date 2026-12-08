"""Path-independent encoding and provenance helpers."""
from datetime import datetime
from hashlib import file_digest, sha256
import json
from pathlib import Path
import unicodedata
from zoneinfo import ZoneInfo

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def digest(value):
    return sha256(canonical(value)).hexdigest()

def pin(path):
    with Path(path).open("rb") as f:
        return file_digest(f,"sha256").hexdigest()

def read(path):
    return json.loads(Path(path).read_bytes())

def beijing():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()

def quote_key(text):
    text=unicodedata.normalize("NFKC",text).replace("’","'").replace("‘","'").replace("\u00ad","")
    return " ".join(text.casefold().split())
