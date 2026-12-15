"""Minimal client for the Manager.io desktop API (read-only).

Config comes from the environment, never from files in this repo:
  MANAGER_API_KEY   access token (Manager -> Settings -> Access Tokens)
  MANAGER_API_URL   optional, defaults to the desktop app's local server

Reads use get()/get_all(). create() is the only write, and only
post_plan.py calls it, after a dry run and Scott's approval.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_URL = "http://127.0.0.1:55667/api2"


class ManagerAPI:
    def __init__(self, base_url=None, api_key=None):
        self.base_url = (base_url or os.environ.get("MANAGER_API_URL") or DEFAULT_URL).rstrip("/")
        self.api_key = api_key or os.environ.get("MANAGER_API_KEY")
        if not self.api_key:
            sys.exit("MANAGER_API_KEY is not set. Export the Manager access token first.")

    def get(self, path, **params):
        query = urllib.parse.urlencode(
            [(k, v) for k, vals in params.items() if vals is not None
             for v in (vals if isinstance(vals, (list, tuple)) else [vals])]
        )
        url = f"{self.base_url}/{path.lstrip('/')}" + (f"?{query}" if query else "")
        req = urllib.request.Request(url, headers={"X-API-KEY": self.api_key, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            sys.exit(f"GET {url} failed: HTTP {e.code} {e.read()[:300]!r}")
        except urllib.error.URLError as e:
            sys.exit(f"Cannot reach Manager at {self.base_url}: {e.reason}. Is the desktop app open?")

    def create(self, form, payload):
        """POST a new entry to a *-form endpoint. Returns the response JSON (includes the new Key)."""
        url = f"{self.base_url}/{form.lstrip('/')}"
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode(), method="POST",
            headers={"X-API-KEY": self.api_key, "Content-Type": "application/json", "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read()
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"POST {url} failed: HTTP {e.code} {e.read()[:500]!r}") from None

    def get_all(self, path, page_size=500, **params):
        """Page through a list endpoint and return every row."""
        rows, skip = [], 0
        while True:
            data = self.get(path, skip=skip, pageSize=page_size, **params)
            batch = _rows(data)
            rows.extend(batch)
            if len(batch) < page_size:
                return rows
            skip += page_size


def _rows(data):
    """List endpoints wrap rows under a key named after the resource; find it."""
    if isinstance(data, list):
        return data
    for v in data.values():
        if isinstance(v, list):
            return v
    return []
