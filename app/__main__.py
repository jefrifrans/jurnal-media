"""Jalankan langsung: python -m app

HOST/PORT/RELOAD bisa diatur lewat env var (default: 127.0.0.1:8000).

Keamanan IP admin: secara default header X-Forwarded-For TIDAK dipercaya, jadi
request.client.host = IP peer TCP asli (tak bisa dipalsukan) → allowlist admin
akurat. Kalau di balik reverse proxy tepercaya, set TRUST_PROXY=1 (opsional
FORWARDED_ALLOW_IPS=<ip-proxy>, default 127.0.0.1) agar IP klien dibaca dari XFF.
"""
import os

import uvicorn

if __name__ == "__main__":
    trust_proxy = os.getenv("TRUST_PROXY", "").lower() in ("1", "true", "yes")
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "").lower() in ("1", "true", "yes"),
        proxy_headers=trust_proxy,
        forwarded_allow_ips=os.getenv("FORWARDED_ALLOW_IPS", "127.0.0.1") if trust_proxy else "",
    )
