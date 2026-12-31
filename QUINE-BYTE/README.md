# QUINE_BYTE — Living Self-Description Engine

An isolated experimental engine for deterministic state evolution, canonical self-description, reconstruction, and cross-runtime verification.

This project is contained under `QUINE-BYTE/` and does not modify Newman-Agent-Terminal application code.

## Model

The engine evolves an 8-bit state using two coupled linear-feedback shift registers (LFSRs). The transition is deterministic and versioned by `spec/quine-byte-spec.json`. A canonical JSON encoding is SHA-256 fingerprinted. The serialized checkpoint contains the spec fingerprint, generation, state byte, and recent bounded history.

The Braille codec maps each byte bijectively to one Unicode Braille Patterns code point. It is a display encoding, not a claim that the glyph itself contains executable semantics.

## Verification

- Python reference and JavaScript engine independently implement the transition.
- Tests cover deterministic transitions, state bounds, Braille round-trips, canonical fingerprint stability, checkpoint reconstruction, tamper rejection, and cross-runtime agreement.
- GitHub Actions runs independent Python and Node workers, then compares their serialized trajectories.
- Stress tests are bounded for predictable CI cost.

A matching state trajectory demonstrates deterministic implementation agreement. It does **not**, by itself, prove semantic self-reproduction or autonomous self-modification.

## Run locally

```sh
python -m unittest discover -s QUINE-BYTE/tests -p 'test_*.py' -v
node QUINE-BYTE/tests/test_engine.js
python QUINE-BYTE/scripts/crosscheck.py
```

See the workflow at `.github/workflows/quine-byte.yml`.
