"""Validate a supplemental cumulative budget and the unchanged B1 workload."""
import ast
from pathlib import Path

from replay import decode, digest, require, utc


def budget_extension(path, stage, requested, base_cap, plan_digest, ledger):
    if path is None:
        require(1 <= requested <= base_cap, "model_authorization_required",
                "A supplemental grant is required above the frozen plan's original cumulative cap")
        return None
    path = path.resolve()
    grant = decode(path.read_bytes())
    stages = grant.get("stages")
    bound = (grant.get("original_cap") == base_cap and grant.get("approved_cap") == requested
             and type(grant.get("additional_starts")) is int and requested == base_cap + grant["additional_starts"]
             and grant["additional_starts"] > 0 and grant.get("plan_sha256") == plan_digest
             and grant.get("ledger") == str(ledger) and type(grant.get("charged_before")) is int
             and 0 <= grant["charged_before"] <= base_cap
             and isinstance(stages, list) and stage in stages
             and grant.get("role") == "user" and isinstance(grant.get("message_id"), str)
             and bool(grant["message_id"]) and isinstance(grant.get("authorized_at"), str))
    require(bound, "model_authorization_mismatch", "The grant must match the approved cumulative count, plan and ledger")
    utc(grant["authorized_at"])
    return grant


def execution_signature(source):
    """Ignore CLI and admission code, retaining workload execution after admission begins."""
    module = ast.parse(source)
    workload = []
    for node in module.body:
        if isinstance(node, ast.ImportFrom) and node.module == "capacity_authorization":
            continue
        if isinstance(node, ast.FunctionDef) and node.name == "command":
            continue
        if isinstance(node, ast.FunctionDef) and node.name == "run_model_stage":
            for index, statement in enumerate(node.body):
                if isinstance(statement, ast.Assign) and any(
                    isinstance(target, ast.Name) and target.id == "schedule" for target in statement.targets
                ):
                    node.body = node.body[index:]
                    break
            else:
                raise ValueError("Missing stage schedule")
            calls = [child for child in ast.walk(node) if isinstance(child, ast.Call)
                     and isinstance(child.func, ast.Name) and child.func.id == "StartLedger"]
            if len(calls) != 1 or len(calls[0].args) != 4:
                raise ValueError("Missing shared ledger admission")
            calls[0].args[1] = ast.Constant("approved cumulative limit")
        workload.append(node)
    return digest(ast.dump(ast.Module(body=workload, type_ignores=[])).encode("utf-8"))


def equivalent_b1_runner(reference_path, identity_path, reference_sources, runner, grant_path, grant):
    expected = reference_sources["check_capacity.py"]
    source = runner.read_bytes()
    required = {"check_capacity.py", "capacity_http.py", "capture_http.py", "dsh.py",
                "dsh_bridge.mjs", "reporting.py", "runtime-lock.json"}
    if set(reference_sources) != required or any(
        digest(runner.with_name(file).read_bytes()) != reference_sources[file]
        for file in required - {"check_capacity.py"}
    ):
        return False
    if digest(source) == expected:
        return True
    if grant is None or grant.get("b1_summary_sha256") != digest(reference_path.read_bytes()) or (
        grant.get("b1_identity_sha256") != digest(identity_path.read_bytes())
    ):
        return False
    archived = Path(grant_path).resolve().with_name("b1-runner.py")
    if not archived.is_file() or archived.is_symlink():
        return False
    historical = archived.read_bytes()
    return digest(historical) == expected and execution_signature(historical) == execution_signature(source)
