# Reliance Inspector v0.4.0 — Windows Portable Distribution

This directory contains distribution-only code for a Windows x64 executable built from the frozen Reliance Inspector v0.4.0 archive.

## Boundary

The portable wrapper does **not** replace or modify the frozen semantic consumer, frozen offline verifier, canonical case payload, or canonical browser assets. At build time the workflow verifies the archived ZIP SHA-256 and embeds those frozen files byte-for-byte.

The wrapper provides only:

- a loopback HTTP server on `127.0.0.1`;
- browser auto-open;
- a small local Start/Stop window;
- in-process invocation of the exact frozen `verify_evidence.py` so the one-file executable does not depend on a separately installed Python interpreter;
- startup hash checks for the embedded frozen assets.

## Frozen archive

Authoritative software DOI: `10.5281/zenodo.22037607`

Mirrored archive expected SHA-256:

`1fdcb8edb34b13cc263eca3b633de243a7c0a1bd4306ceba5259c30ce9aa567d`

## User experience

Double-click the generated executable. It starts the full local Inspector and opens the browser. Closing the small Reliance Inspector window stops the loopback server.

The binary is a convenience distribution of v0.4.0, not a new semantic release.

## Packaging tool

The build workflow pins PyInstaller 6.22.0. Packaging code is not part of the frozen Reliance Before Closure semantic core.
