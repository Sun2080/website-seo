"""Opt-in local receipts. One aggregate per registered root/workdir, no response data."""
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

STATES = {"PASS", "FAIL", "NOT_RUN"}
MODES = {"static": "静态目录", "offline": "离线响应", "local": "本机 HTTP"}
FIELDS = {"site", "version", "mode", "time", "status", "pages", "summary", "unverified", "scope"}


def key_for(site):
    value = json.dumps([str(site.root), str(site.workdir)], ensure_ascii=True)
    return hashlib.sha256(value.encode()).hexdigest()


def valid(row, key):
    if not isinstance(row, dict) or row.keys() != FIELDS or row["site"] != key:
        return False
    if not (isinstance(row["version"], str) and re.fullmatch(r"\d+(?:\.\d+)+", row["version"])
            and isinstance(row["scope"], str) and re.fullmatch("[0-9a-f]{64}", row["scope"])
            and type(row["pages"]) is int and row["pages"] > 0
            and type(row["unverified"]) is int and row["unverified"] >= 0
            and row["mode"] in MODES and row["status"] in STATES):
        return False
    summary = row["summary"]
    if not (isinstance(summary, dict) and summary.keys() == STATES
            and all(type(n) is int and n >= 0 for n in summary.values())
            and sum(summary.values()) >= row["pages"]):
        return False
    date = datetime.fromisoformat(row["time"])
    if date.tzinfo is None or date.isoformat(timespec="seconds") != row["time"]:
        return False
    missing = summary["NOT_RUN"] or row["unverified"]
    return row["status"] == ("FAIL" if summary["FAIL"] else "NOT_RUN" if missing else "PASS")


def read(repo, site):
    if site.error:
        return {"state": "unknown"}
    key = key_for(site)
    file = repo / ".seo-local" / (key + ".json")
    try:
        if file.parent.is_symlink() or file.is_symlink():
            return {"state": "invalid"}
        if not file.exists():
            return {"state": "unknown"}
        if file.is_file() and file.stat().st_size <= 4096:
            row = json.loads(file.read_text(encoding="utf-8"))
            if valid(row, key):
                return dict(state="recorded", **row)
    except (OSError, TypeError, ValueError, RecursionError, OverflowError):
        pass
    return {"state": "invalid"}


def save(repo, site, report):
    key = key_for(site)
    row = {k: report[k] for k in FIELDS - {"site", "unverified"}}
    row.update(site=key, unverified=len(report.get("comparison", {}).get("unverified", [])))
    if site.error or not valid(row, key) or read(repo, site)["state"] == "invalid":
        raise ValueError("Invalid local receipt")
    directory = repo / ".seo-local"
    directory.mkdir(mode=0o700, exist_ok=True)
    dest = directory / (key + ".json")
    with tempfile.NamedTemporaryFile(mode="w", dir=directory, encoding="utf-8", delete=False) as handle:
        json.dump(row, handle, sort_keys=True)
    try:
        os.replace(handle.name, dest)
    finally:
        Path(handle.name).unlink(missing_ok=True)
