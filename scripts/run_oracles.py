#!/usr/bin/env python3
"""Run the frozen reference slice and its negative controls. Python 3.9+, offline."""
import ast
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

TRACKS = Path(__file__).resolve().parents[1] / "tracks"
MIGRATE = TRACKS / "lean_migrate"
MANIFEST_SHA256 = "c46a8a513fd24639854d908b1d1d3f0f87ab2b9bc68c66f530579cef8b12293a"
PROBES = (0, 99, 100, 101, 0xFFFFFFFF)
INVALID = (-1, 0x100000000)
sys.dont_write_bytecode = True
sys.path[:0] = [str(MIGRATE), str(TRACKS / "cad_fluidic_dfm")]


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def statement_matches(source, manifest):
    match = re.search(r"^theorem\s+(.+?)\s*:= by", source, re.M | re.S)
    return bool(match and digest("theorem " + " ".join(match[1].split())) == manifest["statement_sha256"])


def check_sources():
    # read_text normalizes line endings across LF and CRLF checkouts.
    raw = (MIGRATE / "manifest.json").read_text(encoding="utf-8")
    if digest(raw) != MANIFEST_SHA256:
        raise ValueError("manifest drift")
    manifest = json.loads(raw)
    sources = {}
    for filename, expected in manifest["source_sha256"].items():
        source = (MIGRATE / filename).read_text(encoding="utf-8")
        if digest(source) != expected:
            raise ValueError(f"source drift in {filename}")
        sources[filename] = source
    lean = sources["Equiv.lean"]
    if not statement_matches(lean, manifest) or re.search(r"\b(sorryAx|sorry|admit|axiom)\b", lean):
        raise ValueError("untrusted Lean declaration")
    weakened = lean.replace("(u : UInt32)", "(u : UInt32) (h : u > 100)")
    if statement_matches(weakened, manifest):
        raise ValueError("failed to detect a weakened theorem")
    tree = ast.parse(sources["legacy.py"])
    fn, = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    expected = ast.parse("return max(usage - 100, 0)").body[0]
    if fn.name != "compute_overage" or ast.dump(fn.body[-1]) != ast.dump(expected):
        raise ValueError("Python return AST drift")
    return manifest, sources


def run_tool(args, **kwargs):
    return subprocess.run(args, encoding="utf-8", capture_output=True, timeout=30, **kwargs)


def check_kernel(manifest, source):
    skipped = {"status": "skipped", "reason": "Lean 4.36.0 unavailable", "axioms": None}
    lean = shutil.which("lean")
    if not lean:
        return skipped
    command = [lean]
    # An unqualified elan proxy can download a default compiler. Only use local toolchains.
    elan = shutil.which("elan")
    if elan and Path(elan).parent == Path(lean).parent:
        toolchain = "leanprover/lean4:v" + manifest["lean_version"]
        installed = run_tool([elan, "toolchain", "list"], check=True).stdout.splitlines()
        if not any(row.split()[:1] == [toolchain] for row in installed):
            return skipped
        command = [elan, "run", toolchain, "lean"]
    version = run_tool(command + ["--version"], check=True).stdout
    if "version " + manifest["lean_version"] + "," not in version:
        return skipped
    theorem = manifest["theorem"]
    # Lean elaborates the type, including implicit arguments, before we hash it.
    query = source + "\nset_option pp.all true in\n#check @" + theorem + "\n"
    result = run_tool(command + ["--stdin"], input=query, check=True)
    report, _, signature = result.stdout.partition("\n")
    match = re.fullmatch(rf"'{theorem}' depends on axioms: \[(.*?)\]", report)
    if not match:
        raise ValueError(f"unexpected Lean axiom receipt: {report}")
    used = [name.strip() for name in match[1].split(",")]
    if set(used) - set(manifest["allowed_axioms"]):
        raise ValueError(f"unauthorized axiom: {used}")
    actual = digest(" ".join(signature.split()))
    if actual != manifest["elaborated_type_sha256"]:
        raise ValueError("elaborated Lean type drift")
    return {"status": "verified", "version": manifest["lean_version"], "axioms": used,
            "elaborated_type_sha256": actual}


def python_probes():
    from legacy import compute_overage
    expected = [compute_overage(u) for u in PROBES]
    if expected != [0, 0, 0, 1, 4294967195]:
        raise ValueError("incorrect Python boundary values")
    for u in INVALID:
        try:
            compute_overage(u)
        except ValueError:
            continue
        raise ValueError(f"Python accepted {u}")
    return expected


def rust_probes(source):
    rustc = shutil.which("rustc")
    if not rustc:
        # Only interpret this pinned single-expression port, never arbitrary Rust.
        match = re.match(r"pub fn compute_overage\(usage: u32\) -> u32 \{\s*"
                         r"usage\.saturating_sub\((\d+)\)\s*\}", source)
        if not match:
            raise ValueError("unsupported Rust function")
        limit = int(match[1])
        return "source_model", [0 if u < limit else u - limit for u in PROBES]
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / ("ported.exe" if os.name == "nt" else "ported")
        run_tool([rustc, str(MIGRATE / "ported.rs"), "-o", str(exe)], cwd=tmp, check=True)
        result = run_tool([str(exe), *map(str, PROBES)], check=True)
        for u in INVALID:
            rejection = run_tool([str(exe), str(u)])
            if rejection.returncode != 2 or rejection.stdout:
                raise ValueError(f"Rust failed to reject {u} cleanly")
        return "compiled", [int(line) for line in result.stdout.splitlines()]


def run():
    import audit_demo
    manifest, sources = check_sources()
    expected = python_probes()
    with ThreadPoolExecutor(max_workers=2) as pool:
        kernel = pool.submit(check_kernel, manifest, sources["Equiv.lean"])
        rust = pool.submit(rust_probes, sources["ported.rs"])
        cad = audit_demo.run()
        mode, observed = rust.result()
        proof = kernel.result()
    if observed != expected:
        raise ValueError(f"port mismatch: {observed} vs {expected}")
    wrapping = [(u - 100) & 0xFFFFFFFF for u in PROBES]
    if wrapping == expected:
        raise ValueError("probes missed unsigned underflow")
    return {
        "status": "PASS",
        "lean_migrate": {
            "theorem": manifest["theorem"], "source_contract": "verified", "kernel": proof,
            "rust": mode, "inputs": PROBES, "outputs": observed, "matched": len(expected),
            "python_rejected": INVALID, "rust_rejected": INVALID if mode == "compiled" else None,
            "drift_rejected": ["weakened_precondition", "wrapping_sub"],
        },
        "cad_fluidic_dfm": cad,
    }


if __name__ == "__main__":
    start = time.perf_counter()
    try:
        receipt = run()
    except Exception as error:
        receipt = {"status": "NEEDS_FIX", "reason": str(error)}
        if isinstance(error, subprocess.CalledProcessError):
            receipt["diagnostic"] = (error.stdout + error.stderr).strip()
    receipt["elapsed_ms"] = round((time.perf_counter() - start) * 1000)
    print(json.dumps(receipt, indent=2))
    sys.exit(0 if receipt["status"] == "PASS" else 1)
