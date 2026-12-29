#!/usr/bin/env python3
"""Materialize and build an exact reviewed NAT improvement, not model proposals.

The candidate is independently exercised in the existing no-network Docker
harness. No provider calls, branch writes, or production deployment.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import tempfile

import publication_gate as gate
from review_contract import _unique, _constant
from run import test_source

SCHEMA = "nat-reviewed-self-build-v1"


def _compile_checked(source, target):
    py_compile.compile(str(source), cfile=str(target), dfile="nat.py",
                       doraise=True, invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
    raw = target.read_bytes()
    if (len(raw) <= 16 or raw[:4] != importlib.util.MAGIC_NUMBER
            or int.from_bytes(raw[4:8], "little") != 3
            or raw[8:16] != importlib.util.source_hash(source.read_bytes())):
        raise ValueError("Compiled artifact is not checked-hash bytecode for exact source")
    return raw


def _output_path(output, runner_temp):
    p = Path(output)
    if p.is_symlink() or p.exists() or not p.parent.resolve(strict=True).is_relative_to(runner_temp):
        raise ValueError("Build output must be a new directory under trusted runner temp")
    return p


def build(base, receipt, *, base_commit, main_commit, controller_commit, run_id,
          runner_temp, output):
    """Produce actual source/bytecode only after receipt and positive runtime verification."""
    candidate = gate.validate_receipt(receipt, base, actual_development=base_commit,
        actual_main=main_commit, expected_controller=controller_commit, expected_run_id=run_id)
    recipe = gate.select_recipe(base)
    if recipe.recipe_id != receipt["recipe_id"] or candidate != gate.derive(base):
        raise ValueError("Receipt does not select current reviewed recipe")
    runner_temp = Path(runner_temp).resolve(strict=True)
    output = _output_path(output, runner_temp)
    with tempfile.TemporaryDirectory(prefix="nat-selfbuild-", dir=runner_temp) as td:
        root = Path(td)
        source = root / "nat.py"
        source.write_bytes(candidate)
        materialized = source.read_bytes()
        if materialized != candidate or gate.sha(materialized) != receipt["candidate_sha256"]:
            raise ValueError("Materialized build source mismatch")
        first = _compile_checked(source, root / "nat.pyc")
        second = _compile_checked(source, root / "repeat.pyc")
        if first != second:
            raise ValueError("Bytecode build did not reproduce")
        _, harness = gate.harnesses(recipe)
        if test_source(materialized.decode("utf-8"), harness) is not True:
            raise ValueError("Independent materialized runtime verification failed")
        if source.read_bytes() != materialized or (root / "nat.pyc").read_bytes() != first:
            raise ValueError("Build files changed during verification")
        packet = {
            "schema": SCHEMA, "repository": gate.REPOSITORY, "target_ref": gate.TARGET_REF,
            "base_commit": base_commit, "main_commit": main_commit,
            "controller_commit": controller_commit, "run_id": run_id, "run_attempt": "1",
            "publication_receipt_sha256": receipt["receipt_sha256"], "recipe_id": recipe.recipe_id,
            "changed_paths": ["nat.py"], "base_sha256": gate.sha(base),
            "candidate_sha256": gate.sha(materialized),
            "artifacts": {
                "nat.py": {"sha256": gate.sha(materialized), "bytes": len(materialized)},
                "nat.pyc": {"sha256": gate.sha(first), "bytes": len(first)},
            },
            "python_version": sys.version.split()[0], "reproducible_bytecode": True,
            "materialized_candidate_test_passed": True,
            "candidate_harness_sha256": gate.sha(harness.encode()),
            "build_mode": "deterministic-reviewed-source-transition",
            "live_inference_calls": 0, "remote_write_authorized": False,
            "production_deployment": False,
            "limitation": "Candidate is built and tested; not arbitrary model-generated discovery or hosted publication authority."
        }
        packet["manifest_sha256"] = gate.sha(gate.canonical(packet))
        # No output directory or build artifact exists before all checks pass.
        # Exclusive creation refuses stale or concurrent outputs.
        output.mkdir(mode=0o700, exist_ok=False)
        try:
            for name, raw in (("nat.py",materialized),("nat.pyc",first),
                              ("build.json",gate.canonical(packet)+b"\n")):
                with (output / name).open("xb") as stream:
                    stream.write(raw)
            if (output / "nat.py").read_bytes() != materialized or (output / "nat.pyc").read_bytes() != first:
                raise ValueError("Exported build bytes mismatch")
        except BaseException:
            shutil.rmtree(output)
            raise
        return packet


def _ref(name):
    return subprocess.check_output(["git","--no-replace-objects","rev-parse","--verify",name],
                                   text=True,timeout=10).strip()


def _verified_base(commit):
    spec = commit + ":nat.py"
    size = int(subprocess.check_output(["git","--no-replace-objects","cat-file","-s",spec],timeout=10))
    if not 0 < size <= gate.MAX_SOURCE:
        raise ValueError("Unbounded actual development source")
    raw = subprocess.check_output(["git","--no-replace-objects","show",spec],timeout=10)
    if len(raw) != size:
        raise ValueError("Actual development source size changed")
    mode = subprocess.check_output(["git","--no-replace-objects","ls-tree",commit,"nat.py"],
                                  text=True,timeout=10).split()
    if len(mode) != 4 or mode[0] != "100644" or mode[1] != "blob" or mode[3] != "nat.py":
        raise ValueError("Actual development source is not a regular tracked file")
    return raw


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-file",required=True)
    parser.add_argument("--receipt",required=True)
    parser.add_argument("--output-dir",required=True)
    args = parser.parse_args(argv)
    if (os.environ.get("GITHUB_REPOSITORY") != gate.REPOSITORY
            or os.environ.get("GITHUB_REF") != gate.LAB_REF
            or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"):
        parser.error("First-attempt read-only engineering lab required")
    try:
        runner_temp = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
        base = gate._bounded_runner_file(args.base_file,runner_temp)
        receipt = json.loads(gate._bounded_runner_file(args.receipt,runner_temp),
                             object_pairs_hook=_unique,parse_constant=_constant)
        controller_commit = os.environ["GITHUB_SHA"]
        if _ref("HEAD") != controller_commit:
            raise ValueError("Controller checkout does not match run commit")
        base_commit = _ref("refs/nat-proof/development")
        main_commit = _ref("refs/nat-proof/main")
        if base != _verified_base(base_commit):
            raise ValueError("Runner base file differs from actual development ref")
        result = build(base,receipt,base_commit=base_commit,main_commit=main_commit,
            controller_commit=controller_commit,run_id=os.environ["GITHUB_RUN_ID"],
            runner_temp=runner_temp,output=args.output_dir)
        print(gate.canonical(result).decode("ascii"))
        return 0
    except (ValueError,KeyError,OSError,TypeError,RecursionError,subprocess.SubprocessError,py_compile.PyCompileError) as e:
        print("Reviewed self-build rejected:",type(e).__name__,str(e)[:180],file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
