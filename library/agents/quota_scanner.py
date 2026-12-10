import json
import urllib.request
import ssl
import re
import time
from typing import Dict, Any, Optional, Tuple
import psutil
from library.log import logger

# Cache quota data in memory for 5 seconds
_cached_quota: Dict[str, Any] = {}
_last_fetch_time: float = 0.0
_cached_port: Optional[int] = None
_cached_csrf_token: Optional[str] = None

_ssl_ctx = ssl.create_default_context()
_ssl_ctx.check_hostname = False
_ssl_ctx.verify_mode = ssl.CERT_NONE


class QuotaScanner:
    """
    Connects dynamically to the local Antigravity Language Server via authenticated gRPC-Web
    to fetch real-time Models & Quota limits (Gemini, Claude, GPT, Argon, Weekly & 5h limits).
    Auto-discovers ephemeral ports and session CSRF tokens across restarts.
    """

    @classmethod
    def _discover_and_fetch(cls) -> Optional[Tuple[Dict[str, Any], int, str]]:
        target_proc = None
        csrf = None

        for p in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                name = (p.info['name'] or '').lower()
                if 'language_server' in name:
                    target_proc = p
                    cmdline = p.info.get('cmdline') or []
                    for i, arg in enumerate(cmdline):
                        if arg == '--csrf_token' and i + 1 < len(cmdline):
                            csrf = cmdline[i + 1]
                            break
                        elif arg.startswith('--csrf_token='):
                            csrf = arg.split('=', 1)[1]
                            break
                    if target_proc:
                        break
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        if not target_proc:
            return None

        listening_ports = []
        try:
            conns = target_proc.net_connections(kind='inet')
            for c in conns:
                if c.status == 'LISTEN' and c.laddr.ip in ('127.0.0.1', '0.0.0.0'):
                    listening_ports.append(c.laddr.port)
        except Exception:
            pass

        # If CSRF token wasn't in cmdline, attempt to scrape from HTTP port
        if not csrf:
            for port in listening_ports:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}", timeout=1.0) as r:
                        html = r.read().decode("utf-8", errors="ignore")
                        match = re.search(r'"csrfToken":"([^"]+)"', html)
                        if match:
                            csrf = match.group(1)
                            break
                except Exception:
                    pass

        # Probe candidate ports
        payload = json.dumps({"forceRefresh": True}).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "x-codeium-csrf-token": csrf or ""
        }

        for port in listening_ports:
            try:
                url = f"https://127.0.0.1:{port}/exa.language_server_pb.LanguageServerService/RetrieveUserQuotaSummary"
                req = urllib.request.Request(url, data=payload, headers=headers)
                with urllib.request.urlopen(req, context=_ssl_ctx, timeout=2.0) as r:
                    raw = r.read().decode("utf-8", errors="ignore")
                    data = json.loads(raw)
                    res = data.get("response", {})
                    if res and "groups" in res:
                        return res, port, csrf or ""
            except Exception:
                continue

        return None

    @classmethod
    def get_quota_summary(cls, force_refresh: bool = False) -> Dict[str, Any]:
        global _cached_quota, _last_fetch_time, _cached_port, _cached_csrf_token
        now = time.time()

        if not force_refresh and _cached_quota and (now - _last_fetch_time < 5.0):
            return _cached_quota

        # 1. Try with cached port and token if available
        if _cached_port and _cached_csrf_token:
            url = f"https://127.0.0.1:{_cached_port}/exa.language_server_pb.LanguageServerService/RetrieveUserQuotaSummary"
            headers = {
                "Content-Type": "application/json",
                "x-codeium-csrf-token": _cached_csrf_token
            }
            payload = json.dumps({"forceRefresh": True}).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers=headers)

            try:
                with urllib.request.urlopen(req, context=_ssl_ctx, timeout=2.0) as r:
                    raw = r.read().decode("utf-8", errors="ignore")
                    data = json.loads(raw)
                    res = data.get("response", {})
                    if res and "groups" in res:
                        _cached_quota = res
                        _last_fetch_time = now
                        return _cached_quota
            except Exception:
                # Connection refused, timeout, or port changed - invalidate and discover
                _cached_port = None
                _cached_csrf_token = None

        # 2. Dynamic discovery
        discovered = cls._discover_and_fetch()
        if discovered:
            quota_data, port, csrf = discovered
            _cached_quota = quota_data
            _cached_port = port
            _cached_csrf_token = csrf
            _last_fetch_time = now
            return _cached_quota

        logger.debug("QuotaScanner: LanguageServer not running or unreachable")
        return _cached_quota
