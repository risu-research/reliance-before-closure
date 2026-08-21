#!/usr/bin/env python3
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rely import rely

if len(sys.argv) != 4:
    raise SystemExit("usage: python3 src/cli.py CERT.json ACTION.json CONTEXT.json")

def load(path):
    return json.loads(Path(path).read_text())

print(json.dumps(rely(load(sys.argv[1]), load(sys.argv[2]), load(sys.argv[3])),
                 separators=(",", ":")))
