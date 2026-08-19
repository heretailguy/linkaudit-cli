"""Walk a directory tree and classify every symlink it finds.

Nothing here follows a link. The walk uses
``os.walk(followlinks=False)`` and reads targets with ``os.readlink``, so a
loop or a dangling pointer cannot trap the scanner.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path

BROKEN = "broken"
ABSOLUTE = "absolute"
ESCAPE = "escape"
FINE = "fine"

KINDS = (BROKEN, ESCAPE, ABSOLUTE, FINE)


@dataclass(frozen=True)
class LinkRecord:
    """One symlink found during a scan."""

    path: str
    target: str
    kind: str
    depth: int

    def as_dict(self) -> dict:
        """Return a plain dictionary the JSON writer can serialise."""
        return asdict(self)


def classify(link: Path, root: Path) -> str:
    """Return the category for a single link.

    Order matters: a dead pointer is reported as broken even when its target
    is also absolute, because the missing file is the urgent problem.
    """
    target = os.readlink(link)
    if not link.exists():
        return BROKEN
    if os.path.isabs(target):
        return ABSOLUTE
    resolved = Path(os.path.realpath(link))
    try:
        resolved.relative_to(root)
    except ValueError:
        return ESCAPE
    return FINE


def scan(root: Path, max_depth: int | None = None) -> list[LinkRecord]:
    """Collect every symlink under *root*.

    ``max_depth`` counts directory levels below the root, and ``None`` means
    the whole tree. Unreadable directories are skipped instead of aborting
    the run, which matters on backup mounts with mixed ownership.
    """
    root = Path(root).resolve()
    records: list[LinkRecord] = []
    for current, dirnames, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        depth = len(current_path.relative_to(root).parts)
        if max_depth is not None and depth >= max_depth:
            dirnames[:] = []
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            candidate = current_path / name
            if not candidate.is_symlink():
                continue
            try:
                kind = classify(candidate, root)
                target = os.readlink(candidate)
            except OSError:
                kind = BROKEN
                target = ""
            records.append(
                LinkRecord(
                    path=str(candidate.relative_to(root)),
                    target=target,
                    kind=kind,
                    depth=depth,
                )
            )
    return records


def summarise(records: list[LinkRecord]) -> dict[str, int]:
    """Count records per category, always listing all four categories."""
    counts = {kind: 0 for kind in KINDS}
    for record in records:
        counts[record.kind] = counts.get(record.kind, 0) + 1
    return counts
