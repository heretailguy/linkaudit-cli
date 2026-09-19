# linkaudit-cli

A small auditor for symlinks. Give it a directory and it walks the tree
without following links, then reports every pointer that is broken, absolute,
or aimed outside the root. Handy on backup volumes, where an old sqlite
snapshot often leaves a `latest.db` link that no longer resolves.

## Quick start

Clone the checkout and run the module in place:

git clone https://github.com/heretailguy/linkaudit-cli
cd linkaudit-cli
python -m linkaudit /srv/backups

Text output for a tree with three links:

```
root: /srv/backups
links: 3
  broken   nightly/latest.db -> 2024-05-01.db
  escape   nightly/current -> ../../mnt/archive/current.db
  absolute nightly/report -> /srv/backups/reports/last.txt
counts: broken=1, escape=1, absolute=1, fine=0
```

The same data as JSON, which is what most cron jobs want:

python -m linkaudit /srv/backups --json

```json
{
  "root": "/srv/backups",
  "total": 3,
  "counts": {"broken": 1, "escape": 1, "absolute": 1, "fine": 0},
  "links": [
    {"path": "nightly/latest.db", "target": "2024-05-01.db", "kind": "broken", "depth": 1}
  ]
}
```

## How it works

The scanner is one walk with `os.walk(followlinks=False)`. Each symlink is
read with `os.readlink` and placed in a single bucket:

- `broken` - the target does not resolve
- `escape` - a relative target that resolves outside the root
- `absolute` - an absolute target, even if it exists
- `fine` - a relative target that stays inside the root

Broken wins over absolute, so a dead pointer is never hidden by a second
label.

## Options

| flag | default | meaning |
| --- | --- | --- |
| `root` | required | directory to walk |
| `--json` | off | print the JSON document |
| `--max-depth N` | unlimited | stop after N levels below root |
| `--quiet` | off | print nothing, keep the exit code |
| `--fail-on` | `broken` | `broken` or `any` non-fine link |

## Project layout

`linkaudit/scanner.py` walks the tree and classifies links, while
`linkaudit/cli.py` parses arguments and renders text or JSON.

## Tests

python -m unittest discover -s tests -v

## Limitations

The scanner reads metadata only, so it cannot tell whether a target will
still exist after the next rotation. Unreadable directories are skipped
silently instead of being reported.
