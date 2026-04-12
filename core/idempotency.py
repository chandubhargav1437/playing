"""
MedFlow AI - Idempotency Engine
================================
Caches analysis results based on SHA-256 hashes of input files.
Prevents duplicate expensive LLM calls if the user rapidly double-clicks
or uploads the same document payload within a specified TTL.
"""

import hashlib
import json
import logging
import os
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

IDEMPOTENCY_CACHE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "cache",
    "idempotency"
)

# In-memory rapid lookup cache (TTL managed logic)
_memory_cache: Dict[str, Dict[str, Any]] = {}

class IdempotencyEngine:
    def __init__(self, ttl_seconds: int = 3600):
        self.ttl = ttl_seconds
        os.makedirs(IDEMPOTENCY_CACHE_DIR, exist_ok=True)

    def _hash_files(self, input_files: Dict[str, str]) -> str:
        """Generate a deterministic SHA-256 hash across all input files."""
        hasher = hashlib.sha256()
        
        # Sort keys to ensure deterministic hash order
        for key in sorted(input_files.keys()):
            val = input_files[key]
            hasher.update(key.encode("utf-8"))
            
            if os.path.exists(val) and os.path.isfile(val):
                # Hash file contents
                with open(val, "rb") as f:
                    # Read in chunks for memory safety on massive files
                    while chunk := f.read(8192):
                        hasher.update(chunk)
            else:
                # Treat as raw string (e.g. notes)
                hasher.update(val.encode("utf-8"))
                
        return hasher.hexdigest()

    def get_cached_result(self, input_files: Dict[str, str], bypass_cache: bool = False) -> Optional[Dict[str, Any]]:
        if bypass_cache:
            return None
            
        try:
            req_hash = self._hash_files(input_files)
            
            # Check memory cache First Fast-Path
            mem_hit = _memory_cache.get(req_hash)
            if mem_hit:
                logger.info(f"⚡ Idempotency HIT (memory): {req_hash[:8]}")
                return mem_hit

            # Check File Cache Slow-Path
            cache_path = os.path.join(IDEMPOTENCY_CACHE_DIR, f"{req_hash}.json")
            if os.path.exists(cache_path):
                # Verify TTL
                if os.path.getmtime(cache_path) + self.ttl > time.time():
                    with open(cache_path, "r", encoding="utf-8") as f:
                        result = json.load(f)
                    _memory_cache[req_hash] = result
                    logger.info(f"⚡ Idempotency HIT (file): {req_hash[:8]}")
                    return result
                    
        except Exception as e:
            logger.warning(f"Idempotency cache lookup failed: {e}")
            
        return None

    def store_result(self, input_files: Dict[str, str], result: Dict[str, Any]) -> None:
        try:
            req_hash = self._hash_files(input_files)
            _memory_cache[req_hash] = result
            
            cache_path = os.path.join(IDEMPOTENCY_CACHE_DIR, f"{req_hash}.json")
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(result, f)
                
            logger.info(f"💾 Idempotency result cached: {req_hash[:8]}")
        except Exception as e:
            logger.warning(f"Failed to cache idempotency result: {e}")

idempotency_engine = IdempotencyEngine()
