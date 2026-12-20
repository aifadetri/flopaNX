"""Fresh signed release catalogs for both the picker and HOME.

The installed 0.7 supervisor supplies nx. Never trust a release title,
a tag from the HTTP redirect, or the local clock as proof of a release.
"""
import fcntl
import os
import time

import nx


def version_key(version):
    return tuple(map(int, nx.version(version).split('.')))


def newer(entries, current):
    latest = max(entries, key=version_key)
    return latest if version_key(latest) > version_key(current) else None


def last_ok():
    try:
        stamp = int((nx.CACHE/'checked-at').read_text())
        if 0 < stamp <= time.time():
            return stamp
    except (OSError, ValueError):
        pass
    return 0


def last_label():
    stamp = last_ok()
    return time.strftime('%d %b %H:%M', time.localtime(stamp)) if stamp else '--'


def commit(raw):
    entries = nx.catalog(raw)
    if not entries:
        raise ValueError('Empty catalog')
    nx.CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
    # A slow HOME check must not overwrite a newer manual refresh.
    with (nx.CACHE/'catalog.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        known = nx.index()
        current = os.environ.get('NX_VERSION', nx.DEFAULT)
        floor = max(version_key(current), max(map(version_key, known)))
        if max(map(version_key, entries)) < floor:
            raise ValueError('Older catalog')
        nx.atomic(nx.CACHE/'catalog.nx', raw)
        nx.atomic(nx.CACHE/'checked-at', str(int(time.time())).encode())
        return nx.index()


def refresh(report=None):
    for attempt, delay in enumerate((0, .6, 1.5), 1):
        if delay:
            time.sleep(delay)
        if report:
            report(attempt)
        try:
            # Give each redirect its own cache key. The 0.7 downloader
            # enforces HTTPS, a size limit and a bounded socket timeout.
            path = 'latest/download/catalog.nx?check=' + os.urandom(12).hex()
            raw = nx.fetch(path, lambda received, total: None)
            return commit(raw)
        except Exception:
            if attempt == 3:
                raise
