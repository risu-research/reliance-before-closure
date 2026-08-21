#!/usr/bin/env bash
set +e
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE" || exit 1

echo "=== VALIDATE CANONICAL MINIMAL REFERENCE ==="
python3 test/rely_test.py
if [ $? -ne 0 ]; then
  echo "Canonical Python reference tests failed; commissioning not started."
  exit 1
fi

echo
echo "=== FIXTURE CONFORMANCE ==="
python3 oracle/fixture_conformance.py
if [ $? -ne 0 ]; then
  echo "Fixture conformance failed; commissioning not started."
  exit 1
fi

echo
echo "=== INDEPENDENT EXHAUSTIVE ORACLE ==="
python3 oracle/exhaustive.py
if [ $? -ne 0 ]; then
  echo "Oracle failed; commissioning not started."
  exit 1
fi

if command -v node >/dev/null 2>&1 && command -v tsc >/dev/null 2>&1; then
  echo
  echo "=== OPTIONAL TYPESCRIPT CROSS-IMPLEMENTATION CHECK ==="
  tsc -p tsconfig.json
  if [ $? -ne 0 ]; then
    echo "Optional TypeScript rebuild failed."
    exit 1
  fi
  node --test test/rely.test.mjs
  if [ $? -ne 0 ]; then
    echo "Optional TypeScript conformance failed."
    exit 1
  fi
else
  echo
  echo "Node/tsc unavailable; this is OK. Live commissioning uses the canonical zero-dependency Python reference."
fi

echo
echo "=== LIVE END-TO-END COMMISSIONING ==="
python3 commissioning/run_kubernetes.py
RC=$?

echo
echo "Commissioning exit code: $RC"
exit $RC
