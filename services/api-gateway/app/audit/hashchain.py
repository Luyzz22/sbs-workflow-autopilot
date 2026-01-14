import hashlib
import json
from typing import Any, Dict, Optional

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def canonical_json(obj: Dict[str, Any]) -> bytes:
    # stable ordering for deterministic hashing
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

def chain_hash(prev_hash: Optional[str], event_json: Dict[str, Any]) -> str:
    # chain = sha256(prev_hash + canonical(event_json))
    prefix = (prev_hash or "").encode("utf-8")
    payload = prefix + canonical_json(event_json)
    return sha256_hex(payload)
