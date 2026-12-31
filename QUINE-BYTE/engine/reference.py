"""Independent Python reference implementation for QUINE_BYTE."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

SPEC_PATH = Path(__file__).resolve().parents[1] / "spec" / "quine-byte-spec.json"

def load_spec():
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"))

def canonical_spec(spec=None):
    value = spec if spec is not None else load_spec()
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def spec_fingerprint(spec=None):
    return hashlib.sha256(canonical_spec(spec).encode("utf-8")).hexdigest()

def _lfsr(value, taps):
    feedback = 0
    for tap in taps:
        feedback ^= (value >> tap) & 1
    return ((value << 1) & 0xFF) | feedback

def transition(state, spec=None):
    cfg = spec or load_spec()
    if not isinstance(state, int) or not 0 <= state <= 255:
        raise ValueError("state must be an unsigned byte")
    a = _lfsr(state, cfg["lfsr_taps"])
    b = _lfsr(state ^ cfg["mask"], cfg["lfsr_taps"])
    return (a ^ ((b + cfg["seed_polynomial"]) & 0xFF) ^ cfg["mask_polynomial"]) & 0xFF

def braille_encode(value):
    if not isinstance(value, int) or not 0 <= value <= 255:
        raise ValueError("value must be an unsigned byte")
    # Braille dot order: bits 0..7 map to dots 1,2,3,4,5,6,7,8.
    # Unicode codepoint bit order already matches the Braille dot bit positions.
    return chr(0x2800 + value)

def braille_decode(glyph):
    if not isinstance(glyph, str) or len(glyph) != 1 or not 0x2800 <= ord(glyph) <= 0x28FF:
        raise ValueError("expected one Unicode Braille Patterns character")
    return ord(glyph) - 0x2800

def make_checkpoint(generation, state, spec=None, history=None):
    cfg = spec or load_spec()
    if not isinstance(generation, int) or generation < 0:
        raise ValueError("generation must be a non-negative integer")
    if generation > cfg["max_reconstruction_generation"]:
        raise ValueError("generation exceeds reconstruction bound")
    if not isinstance(state, int) or not 0 <= state <= 255:
        raise ValueError("state must be an unsigned byte")
    hist = list(history or [])[-cfg["history_limit"]:]
    if any(not isinstance(x, int) or not 0 <= x <= 255 for x in hist):
        raise ValueError("history entries must be unsigned bytes")
    return {
        "schema": "quine-byte/checkpoint-1",
        "spec_sha256": spec_fingerprint(cfg),
        "generation": generation,
        "state": state,
        "history": hist
    }

def reconstruct(checkpoint, spec=None):
    cfg = spec or load_spec()
    if not isinstance(checkpoint, dict) or checkpoint.get("schema") != "quine-byte/checkpoint-1":
        raise ValueError("invalid checkpoint schema")
    if checkpoint.get("spec_sha256") != spec_fingerprint(cfg):
        raise ValueError("spec fingerprint mismatch")
    generation = checkpoint.get("generation")
    state = checkpoint.get("state")
    history = checkpoint.get("history")
    if not isinstance(generation, int) or not 0 <= generation <= cfg["max_reconstruction_generation"]:
        raise ValueError("invalid or excessive generation")
    if not isinstance(state, int) or not 0 <= state <= 255:
        raise ValueError("invalid state")
    if not isinstance(history, list) or len(history) > cfg["history_limit"]:
        raise ValueError("invalid history")
    if any(not isinstance(x, int) or not 0 <= x <= 255 for x in history):
        raise ValueError("invalid history entry")
    return {"generation": generation, "state": state, "history": list(history)}

class Engine:
    def __init__(self, spec=None):
        self.spec = spec or load_spec()
        self.generation = 0
        self.state = self.spec["seed"]
        self.history = []

    def step(self):
        self.history.append(self.state)
        self.history = self.history[-self.spec["history_limit"]:]
        self.state = transition(self.state, self.spec)
        self.generation += 1
        return self.state

    def checkpoint(self):
        return make_checkpoint(self.generation, self.state, self.spec, self.history)

    @classmethod
    def from_checkpoint(cls, checkpoint, spec=None):
        obj = cls(spec)
        restored = reconstruct(checkpoint, obj.spec)
        obj.generation = restored["generation"]
        obj.state = restored["state"]
        obj.history = restored["history"]
        return obj
