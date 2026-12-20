# SPDX-License-Identifier: GPL-3.0-or-later
"""Run as the ordinary desktop user. Collect all errors in one private tree."""
import errno
import os
from pathlib import Path
import tempfile

if not os.geteuid():
    raise SystemExit("requires non-root guest")
failures = []


def check(name, op, expected=0):
    try:
        op()
        actual = 0
    except OSError as err:
        actual = err.errno
    print(name, actual, "expected", expected)
    if actual != expected:
        failures.append(name)
    return actual == 0


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    src, dst = folder / "src", folder / "alias"
    src.write_bytes(b"one")
    mask = os.umask(0o077)
    try:
        masked = folder / "masked"
        os.close(os.open(masked, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o466))
        if masked.stat().st_mode & 0o777 != 0o400:
            failures.append("file umask")
        sub = folder / "masked-dir"
        sub.mkdir(0o577)
        if sub.stat().st_mode & 0o777 != 0o500:
            failures.append("directory umask")
        sub.chmod(0o700)
    finally:
        os.umask(mask)

    def opened(flags):
        os.close(os.open(src, flags))

    try:
        src.chmod(0)
        check("read-000", lambda: opened(os.O_RDONLY), errno.EACCES)
        src.chmod(0o200)
        check("write-only", lambda: opened(os.O_WRONLY))
        check("rdwr-write-only", lambda: opened(os.O_RDWR), errno.EACCES)
        src.chmod(0o400)
        check("truncate", lambda: opened(os.O_WRONLY | os.O_TRUNC), errno.EACCES)
        src.chmod(0o600)
        folder.chmod(0o555)
        check("existing", lambda: opened(os.O_CREAT | os.O_RDWR))
        check("create", lambda: (folder / "new").touch(), errno.EACCES)
        check("mkdir", lambda: (folder / "child").mkdir(), errno.EACCES)
        check("rename", lambda: src.rename(folder / "moved"), errno.EACCES)
    finally:
        folder.chmod(0o700)
        if not src.exists() and (folder / "moved").exists():
            (folder / "moved").rename(src)
    if src.read_bytes() != b"one":
        failures.append("truncation damaged data")
    if check("link", lambda: os.link(src, dst)):
        check("duplicate", lambda: os.link(src, dst), errno.EEXIST)
        if not src.samefile(dst) or dst.is_symlink() or dst.stat().st_nlink != 2:
            failures.append("link identity")
        dst.write_bytes(b"two")
        if src.read_bytes() != b"two":
            failures.append("alias write")
        src.unlink()
        if dst.read_bytes() != b"two" or dst.stat().st_nlink != 1:
            failures.append("alias lifetime")
print("Failures:", failures)
raise SystemExit(bool(failures))
