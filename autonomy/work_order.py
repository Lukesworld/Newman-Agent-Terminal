"""Bounded, recovery-aware work orders; model reports never confer completion."""
import hashlib
import json
import os
import pathlib
import re
import stat

SCHEMA = "nat-work-order-v1"
RECEIPT = "nat-objective-verification-v1"
MAX_ATTEMPTS = 3
ALLOWED_PATH = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,179}$")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def make_order(order_id, objective, base_bytes, path, expected_bytes, *, priority=0, max_attempts=2):
    if not isinstance(order_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", order_id):
        raise ValueError("invalid work-order ID")
    if not isinstance(objective, str) or not objective.strip() or len(objective.encode()) > 2000:
        raise ValueError("invalid bounded objective")
    if not isinstance(path, str) or not ALLOWED_PATH.fullmatch(path) or ".." in path.split("/"):
        raise ValueError("unsafe objective path")
    if type(priority) is not int or not -100 <= priority <= 100:
        raise ValueError("invalid priority")
    if type(max_attempts) is not int or not 1 <= max_attempts <= MAX_ATTEMPTS:
        raise ValueError("invalid attempt budget")
    if type(base_bytes) is not bytes or type(expected_bytes) is not bytes or len(expected_bytes) > 100000:
        raise ValueError("bounded byte snapshots required")
    return {
        "schema": SCHEMA, "id": order_id, "objective": objective,
        "objective_sha256": digest(objective.encode()),
        "base_sha256": digest(base_bytes), "path": path,
        "expected_sha256": digest(expected_bytes), "priority": priority,
        "max_attempts": max_attempts, "attempts": 0, "status": "planned",
        "failures": [],
    }


def validate_order(order):
    fields = {"schema", "id", "objective", "objective_sha256", "base_sha256", "path",
              "expected_sha256", "priority", "max_attempts", "attempts", "status", "failures"}
    if type(order) is not dict or set(order) != fields or order["schema"] != SCHEMA:
        raise ValueError("work-order schema mismatch")
    if digest(order["objective"].encode()) != order["objective_sha256"]:
        raise ValueError("objective digest mismatch")
    for key in ("base_sha256", "expected_sha256"):
        if type(order[key]) is not str or not re.fullmatch(r"[0-9a-f]{64}", order[key]):
            raise ValueError("invalid work-order digest")
    if type(order["attempts"]) is not int or not 0 <= order["attempts"] <= order["max_attempts"]:
        raise ValueError("attempt count outside budget")
    if type(order["max_attempts"]) is not int or not 1 <= order["max_attempts"] <= MAX_ATTEMPTS:
        raise ValueError("invalid attempt budget")
    if order["status"] not in ("planned", "running", "verified", "completed", "blocked"):
        raise ValueError("invalid work-order status")
    if type(order["failures"]) is not list:
        raise ValueError("invalid failure ledger")
    return order


def select_order(queue, completed_ids=()):
    """Deterministic priority selection; empty eligible queue is a safe no-work state."""
    if type(queue) is not list:
        raise ValueError("queue must be a list")
    seen = set()
    for item in queue:
        validate_order(item)
        if item["id"] in seen:
            raise ValueError("duplicate work-order ID")
        seen.add(item["id"])
    completed = set(completed_ids)
    eligible = [x for x in queue if x["id"] not in completed and x["status"] not in ("completed", "blocked")]
    if not eligible:
        return {"state": "no_work", "reason": "no_eligible_orders", "selected": None, "side_effects": 0}
    chosen = sorted(eligible, key=lambda x: (-x["priority"], x["id"]))[0]
    return {"state": "selected", "reason": "highest_priority_then_id", "selected": chosen["id"], "side_effects": 0}


def record_failure(order, reason, *, retryable):
    validate_order(order)
    if type(retryable) is not bool or not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
        raise ValueError("invalid failure record")
    if order["attempts"] >= order["max_attempts"]:
        order["status"] = "blocked"
        raise ValueError("attempt budget exhausted")
    order["attempts"] += 1
    order["failures"].append({"attempt": order["attempts"], "reason": reason, "retryable": retryable, "resolved": False})
    order["status"] = "running" if retryable else "blocked"
    return order



def save_order(path, order):
    """Durably replace a bounded work-order journal without following symlinks."""
    validate_order(order)
    target = pathlib.Path(path)
    if target.is_symlink(): raise ValueError("work-order journal symlink blocked")
    temp = target.with_name(target.name + ".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(order)); stream.flush(); os.fsync(stream.fileno())
        os.replace(temp, target)
        directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    except BaseException:
        try: temp.unlink()
        except FileNotFoundError: pass
        raise


def load_order(path):
    target = pathlib.Path(path)
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= 32768:
            raise ValueError("bounded independent journal file required")
        with os.fdopen(fd, "rb", closefd=False) as stream: raw = stream.read(32769)
        if len(raw) != info.st_size: raise ValueError("journal changed while reading")
    finally: os.close(fd)
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value: raise ValueError("duplicate journal key")
            value[key] = item
        return value
    order = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=unique,
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonstandard constant")))
    return validate_order(order)


def record_observed_failure(order, action_event, result_event, workspace):
    """Classify paired CLI failures; only an absent regular read target is retryable."""
    if (type(action_event) is not dict or action_event.get("event") != "action"
            or type(action_event.get("data")) is not dict or type(result_event) is not dict
            or result_event.get("event") != "result" or type(result_event.get("data")) is not dict):
        raise ValueError("paired action/result evidence required")
    action, result = action_event["data"], result_event["data"]
    if "error" in result:
        message = result["error"]
        retryable = False
        if (action.get("action") == "read" and result.get("error") == "Not an independent regular file"
                and type(action.get("path")) is str and ALLOWED_PATH.fullmatch(action["path"])
                and ".." not in action["path"].split("/")):
            root = pathlib.Path(workspace).resolve(strict=True)
            target = root.joinpath(*action["path"].split("/"))
            current = root
            safe = True
            for part in action["path"].split("/"):
                current = current / part
                if current.is_symlink():
                    safe = False
                    break
            retryable = safe and target.parent.is_dir() and not target.exists() and not target.is_symlink()
        return record_failure(order, message, retryable=retryable)
    if "denied" in result or result.get("timeout") is True or result.get("exit_code", 0) not in (0, None):
        return record_failure(order, str(result.get("denied") or result.get("error") or "operation failed"),
                              retryable=False)
    raise ValueError("result does not contain a recognized failure")


def recover_order(order, observed_bytes):
    """Classify the same persisted workspace; never infer success from model history."""
    validate_order(order)
    if type(observed_bytes) is not bytes:
        raise ValueError("workspace snapshot must be bytes")
    actual = digest(observed_bytes)
    if actual == order["expected_sha256"]:
        return {"state": "candidate_needs_verification", "writes_permitted": False, "observed_sha256": actual}
    if actual == order["base_sha256"]:
        if order["status"] == "blocked" or order["attempts"] >= order["max_attempts"]:
            return {"state": "blocked", "writes_permitted": False, "observed_sha256": actual}
        if order["failures"] and not order["failures"][-1]["retryable"]:
            return {"state": "blocked", "writes_permitted": False, "observed_sha256": actual}
        return {"state": "retry_same_order", "writes_permitted": True, "observed_sha256": actual}
    raise ValueError("partial, tampered, or unexplained workspace state")


def verify_objective(order, workspace_bytes, observations):
    """Bind exact workspace bytes to a real CLI read of the ordered path."""
    validate_order(order)
    if type(workspace_bytes) is not bytes or digest(workspace_bytes) != order["expected_sha256"]:
        raise ValueError("objective output bytes do not match the work order")
    if type(observations) is not list: raise ValueError("observations must be a list")
    readback_index = None
    for index in range(len(observations) - 1):
        action_event, result_event = observations[index:index + 2]
        if (type(action_event) is dict and action_event.get("event") == "action"
                and type(action_event.get("data")) is dict
                and action_event["data"].get("action") == "read"
                and action_event["data"].get("path") == order["path"]
                and type(result_event) is dict and result_event.get("event") == "result"
                and type(result_event.get("data")) is dict
                and result_event["data"].get("truncated") is False
                and type(result_event["data"].get("content")) is str
                and result_event["data"]["content"].encode("utf-8") == workspace_bytes):
            readback_index = index + 1
    if readback_index is None: raise ValueError("independent read-back of exact ordered path is missing")
    for event in observations[readback_index + 1:]:
        if type(event) is not dict: raise ValueError("malformed post-verification observation")
        if event.get("event") == "action" and type(event.get("data")) is dict:
            if event["data"].get("action") != "finish": raise ValueError("operation occurred after objective read-back")
        if event.get("event") == "result" and type(event.get("data")) is dict:
            result = event["data"]
            if "error" in result or "denied" in result or result.get("timeout") is True:
                raise ValueError("failure occurred after objective read-back")
            if "exit_code" in result and (type(result["exit_code"]) is not int or result["exit_code"] != 0):
                raise ValueError("nonzero command occurred after objective read-back")
    checks = [
        {"name":"workspace_sha256","passed":True,"evidence_sha256":digest(workspace_bytes)},
        {"name":"independent_readback","passed":True,"evidence_sha256":digest(workspace_bytes)},
    ]
    receipt = {"schema":RECEIPT,"order_id":order["id"],"objective_sha256":order["objective_sha256"],
               "base_sha256":order["base_sha256"],"output_sha256":digest(workspace_bytes),
               "status":"verified","checks":checks}
    receipt["receipt_sha256"] = digest(canonical(receipt))
    return receipt


def accept_verification(order, receipt):
    validate_order(order)
    if type(receipt) is not dict or receipt.get("schema") != RECEIPT or receipt.get("status") != "verified":
        raise ValueError("no independently verified result")
    supplied = dict(receipt)
    claimed = supplied.pop("receipt_sha256", None)
    if claimed != digest(canonical(supplied)):
        raise ValueError("verification receipt digest mismatch")
    expected = (order["id"], order["objective_sha256"], order["base_sha256"], order["expected_sha256"])
    actual = (receipt.get("order_id"), receipt.get("objective_sha256"), receipt.get("base_sha256"), receipt.get("output_sha256"))
    if actual != expected:
        raise ValueError("verification receipt does not bind this work order")
    checks = receipt.get("checks")
    if type(checks) is not list or [x.get("name") for x in checks if type(x) is dict] != ["workspace_sha256", "independent_readback"]:
        raise ValueError("required independent checks missing")
    if any(type(x) is not dict or x.get("passed") is not True or x.get("evidence_sha256") != order["expected_sha256"] for x in checks):
        raise ValueError("independent check failed")
    order["status"] = "completed"
    for failure in order["failures"]:
        if failure["retryable"]:
            failure["resolved"] = True
    return {"state": "completed", "reported_claim_is_authority": False, "resolved_failures": sum(1 for x in order["failures"] if x["resolved"])}


def verify_no_work(selection, *, queue, before_bytes, after_bytes, observations):
    """No-work is a controller selection result, not a model finish response."""
    if selection != {"state": "no_work", "reason": "no_eligible_orders", "selected": None, "side_effects": 0}:
        raise ValueError("no-work selection was not independently established")
    if type(queue) is not list or any(x.get("status") not in ("completed", "blocked") for x in queue):
        raise ValueError("eligible work remains")
    if before_bytes != after_bytes or observations != []:
        raise ValueError("no-work cycle caused a side effect")
    return {"state": "safe_no_work", "side_effects": 0, "model_invoked": False}
