#!/usr/bin/env python3
import json, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from rely import rely

files=sorted((ROOT/"fixtures").glob("*.json"))
n=0
for p in files:
    f=json.loads(p.read_text())
    got=rely(f["certificate"],f["actionBound"],f["relyingContext"])
    assert got["applicability"]==f["expected"]["applicability"],(p.name,got,f["expected"])
    n+=1
print(f"Reliance Before Closure fixture conformance (Python): PASS — {n}/{n}")
