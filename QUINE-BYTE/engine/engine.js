"use strict";
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const SPEC_PATH = path.join(__dirname, "..", "spec", "quine-byte-spec.json");
function loadSpec() { return JSON.parse(fs.readFileSync(SPEC_PATH, "utf8")); }
function canonicalSpec(spec = loadSpec()) {
  const sort = value => Array.isArray(value) ? value.map(sort) :
    value && typeof value === "object" ? Object.fromEntries(Object.keys(value).sort().map(k => [k, sort(value[k])])) : value;
  return JSON.stringify(sort(spec));
}
function specFingerprint(spec = loadSpec()) {
  return crypto.createHash("sha256").update(canonicalSpec(spec), "utf8").digest("hex");
}
function lfsr(value, taps) {
  let feedback = 0;
  for (const tap of taps) feedback ^= (value >>> tap) & 1;
  return ((value << 1) & 255) | feedback;
}
function transition(state, spec = loadSpec()) {
  if (!Number.isInteger(state) || state < 0 || state > 255) throw new RangeError("state must be an unsigned byte");
  const a = lfsr(state, spec.lfsr_taps);
  const b = lfsr(state ^ spec.mask, spec.lfsr_taps);
  return (a ^ ((b + spec.seed_polynomial) & 255) ^ spec.mask_polynomial) & 255;
}
function brailleEncode(value) {
  if (!Number.isInteger(value) || value < 0 || value > 255) throw new RangeError("value must be an unsigned byte");
  return String.fromCodePoint(0x2800 + value);
}
function brailleDecode(glyph) {
  if (typeof glyph !== "string" || [...glyph].length !== 1) throw new TypeError("expected one Braille character");
  const cp = glyph.codePointAt(0);
  if (cp < 0x2800 || cp > 0x28ff) throw new RangeError("expected Unicode Braille Patterns");
  return cp - 0x2800;
}
function makeCheckpoint(generation, state, spec = loadSpec(), history = []) {
  if (!Number.isInteger(generation) || generation < 0 || generation > spec.max_reconstruction_generation) throw new RangeError("invalid generation");
  if (!Number.isInteger(state) || state < 0 || state > 255) throw new RangeError("invalid state");
  if (!Array.isArray(history) || history.some(x => !Number.isInteger(x) || x < 0 || x > 255)) throw new TypeError("invalid history");
  return { schema:"quine-byte/checkpoint-1", spec_sha256:specFingerprint(spec), generation, state, history:history.slice(-spec.history_limit) };
}
function reconstruct(checkpoint, spec = loadSpec()) {
  if (!checkpoint || checkpoint.schema !== "quine-byte/checkpoint-1") throw new TypeError("invalid checkpoint schema");
  if (checkpoint.spec_sha256 !== specFingerprint(spec)) throw new Error("spec fingerprint mismatch");
  if (!Number.isInteger(checkpoint.generation) || checkpoint.generation < 0 || checkpoint.generation > spec.max_reconstruction_generation) throw new RangeError("invalid or excessive generation");
  if (!Number.isInteger(checkpoint.state) || checkpoint.state < 0 || checkpoint.state > 255) throw new RangeError("invalid state");
  if (!Array.isArray(checkpoint.history) || checkpoint.history.length > spec.history_limit || checkpoint.history.some(x => !Number.isInteger(x) || x < 0 || x > 255)) throw new TypeError("invalid history");
  return { generation:checkpoint.generation, state:checkpoint.state, history:[...checkpoint.history] };
}
class Engine {
  constructor(spec = loadSpec()) { this.spec=spec; this.generation=0; this.state=spec.seed; this.history=[]; }
  step() {
    this.history.push(this.state);
    this.history=this.history.slice(-this.spec.history_limit);
    this.state=transition(this.state,this.spec);
    this.generation++;
    return this.state;
  }
  checkpoint() { return makeCheckpoint(this.generation,this.state,this.spec,this.history); }
  static fromCheckpoint(checkpoint,spec=loadSpec()) {
    const restored=reconstruct(checkpoint,spec), engine=new Engine(spec);
    engine.generation=restored.generation; engine.state=restored.state; engine.history=restored.history;
    return engine;
  }
}
module.exports={loadSpec,canonicalSpec,specFingerprint,transition,brailleEncode,brailleDecode,makeCheckpoint,reconstruct,Engine};
