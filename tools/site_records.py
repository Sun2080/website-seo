"""Opt-in local receipts. One aggregate per registered site, input and policy, no response data."""
import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

STATES = {"PASS", "FAIL", "NOT_RUN"}
MODES = {"static": "静态目录", "offline": "离线响应", "local": "本机 HTTP"}
MAX_RECEIPT = 4 * 1024 * 1024
FIELDS = {"site", "version", "mode", "time", "status", "pages", "summary", "unverified", "scope"}


def key_for(site):
    value = json.dumps([str(site.root), str(site.workdir)], ensure_ascii=True)
    return hashlib.sha256(value.encode()).hexdigest()


def check_id(key, item):
    # Bind an outstanding failure to its original page/sample, signal and agent.
    place = item.get("path", item.get("sample"))
    value = json.dumps([key, place, item["check"], item["agent"]], separators=(",", ":"))
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate receipt key")
    return data


def valid(row, key, series=None):
    fields = FIELDS if series is None else FIELDS | {"series", "max_pages", "open_failure", "pending"}
    if not isinstance(row, dict) or row.keys() != fields or row["site"] != key:
        return False
    if not (isinstance(row["version"], str) and re.fullmatch(r"\d+(?:\.\d+)+", row["version"])
            and isinstance(row["scope"], str) and re.fullmatch("[0-9a-f]{64}", row["scope"])
            and type(row["pages"]) is int and row["pages"] > 0
            and type(row["unverified"]) is int and row["unverified"] >= 0
            and row["mode"] in MODES and row["status"] in STATES):
        return False
    if series is not None:
        pending = row["pending"]
        if (not isinstance(pending, list)
                or not all(isinstance(t, str) and re.fullmatch("[0-9a-f]{20}", t) for t in pending)
                or pending != sorted(set(pending))):
            return False
        if (row["series"] != series or type(row["max_pages"]) is not int or row["max_pages"] < row["pages"]
                or type(row["open_failure"]) is not bool or bool(pending) and not row["open_failure"]
                or row["status"] == "FAIL" and not pending
                or row["status"] == "PASS" and row["pages"] == row["max_pages"] and row["open_failure"] != bool(pending)):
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


def read(repo, site, *, updating=False):
    """Keep v2.4 receipts visible without claiming they describe a current range."""
    if site.error:
        return {"state": "unknown"}
    directory = repo / ".seo-local"
    key = key_for(site)
    rows = []
    invalid = False
    try:
        if directory.is_symlink():
            return {"state": "invalid"}
        if not directory.exists():
            return {"state": "unknown"}
        for file in directory.iterdir():
            match = re.fullmatch(key + r"(?:\.([0-9a-f]{64}))?\.json", file.name)
            if not match:
                continue
            try:
                if not file.is_symlink() and file.is_file() and file.stat().st_size <= MAX_RECEIPT:
                    row = json.loads(file.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
                    if valid(row, key, match[1]):
                        if match[1]:
                            # Earlier receipts could retain this bit after the last repair.
                            row["open_failure"] = bool(row["pending"])
                            if not updating:
                                row["pending_count"] = len(row.pop("pending"))
                        rows.append((datetime.fromisoformat(row["time"]), file.stat().st_mtime_ns, row))
                        continue
            except (OSError, TypeError, ValueError, RecursionError, OverflowError):
                pass
            invalid = True
    except OSError:
        return {"state": "invalid"}
    if not rows:
        return {"state": "invalid" if invalid else "unknown"}
    ranges = [item[2] for item in sorted(rows, key=lambda item: item[:2], reverse=True)]
    combined = "NOT_RUN" if invalid else "PASS"
    for row in ranges:
        if row["status"] == "FAIL" or row.get("open_failure"):
            combined = "FAIL"
            break
        if row["status"] != "PASS" or row["pages"] < row.get("max_pages", 0):
            combined = "NOT_RUN"
    return dict(state="recorded", **ranges[0], ranges=ranges, combined=combined, invalid=invalid)


def series_key(mode, scope, source):
    return hashlib.sha256(json.dumps([mode, scope, source]).encode()).hexdigest()


def pending_static(repo, site, source, scope):
    series = series_key("static", scope, source)
    existing = read(repo, site, updating=True)
    return next((r["pending"] for r in existing.get("ranges", []) if r.get("series") == series), ())


@contextmanager
def writer_lock(directory):
    """Serialize receipt updates, leaving HTTP and directory scans outside the lock."""
    if directory.is_symlink():
        raise ValueError("Invalid receipt directory")
    directory.mkdir(mode=0o700, exist_ok=True)
    if os.name == "nt":
        import msvcrt
        # Windows byte locks require a stable file. Never replace or unlink it.
        lock = directory / ".write.lock"
        if lock.is_symlink() or (lock.exists() and not lock.is_file()):
            raise ValueError("Invalid lock file")
        with lock.open("a+b") as handle:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        return
    import fcntl
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def save(repo, site, report, source):
    if site.error:
        raise ValueError("Invalid site")
    with writer_lock(repo / ".seo-local"):
        _save_locked(repo, site, report, source)


def _save_locked(repo, site, report, source):
    key = key_for(site)
    series = series_key(report["mode"], report["scope"], source)
    existing = read(repo, site, updating=True)
    if existing["state"] == "invalid" or existing.get("invalid"):
        raise ValueError("Invalid local receipt")
    old = next((r for r in existing.get("ranges", []) if r.get("series") == series), {})
    peak = max(old.get("max_pages", 0), report["pages"])
    pending = set(old.get("pending", []))
    for item in report["checks"]:
        if item["check"] == "internal_links":
            pending.difference_update(item.get("rechecked", ()))
            pending.update(item.get("issues", ()))
        elif item["status"] == "FAIL":
            pending.add(check_id(key, item))
        elif pending and item["status"] == "PASS":
            pending.discard(check_id(key, item))
    unverified = report.get("comparison", {}).get("unverified", [])
    for item in unverified:
        # A supplied baseline may predate local recording. Only former failures
        # carry over as failures. Lost PASS/NOT_RUN evidence has a prior field.
        if "prior" not in item:
            if item["check"] == "internal_links":
                pending.update(item["issues"])
            else:
                pending.add(check_id(key, item))
    row = {k: report[k] for k in FIELDS - {"site", "unverified"}}
    row.update(site=key, series=series, max_pages=peak, open_failure=bool(pending), pending=sorted(pending),
               unverified=len(unverified))
    data = json.dumps(row, sort_keys=True)
    if not valid(row, key, series) or len(data) > MAX_RECEIPT:
        raise ValueError("Invalid or oversized result")
    directory = repo / ".seo-local"
    dest = directory / (key + "." + series + ".json")
    handle = tempfile.NamedTemporaryFile(mode="w", dir=directory, encoding="utf-8", delete=False)
    try:
        with handle:
            handle.write(data)
        os.replace(handle.name, dest)
    finally:
        Path(handle.name).unlink(missing_ok=True)
