"""Fail-closed execution harness for deterministic, resumable local stages."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class HarnessError(RuntimeError):
    """Base harness error."""


class HarnessConfigError(HarnessError):
    """Registry or declared path is unsafe/invalid."""


class HarnessBusy(HarnessError):
    """Another runner owns the pipeline lock."""


@dataclass(frozen=True)
class StageSpec:
    stage_id: str
    depends_on: tuple[str, ...]
    command: tuple[str, ...]
    gate_path: str
    pass_gates: tuple[str, ...]
    outputs: tuple[str, ...]
    timeout_seconds: float


@dataclass(frozen=True)
class PipelineRegistry:
    path: Path
    root: Path
    schema_version: int
    pipeline_id: str
    edition: str
    plan: str
    spec: str
    ledger: str
    lock: str
    logs: str
    pinned_inputs: tuple[tuple[str, str], ...]
    stages: tuple[StageSpec, ...]
    registry_sha256: str
    plan_sha256: str
    spec_sha256: str

    @property
    def stage_map(self) -> dict[str, StageSpec]:
        return {stage.stage_id: stage for stage in self.stages}


@dataclass(frozen=True)
class ValidationResult:
    status: str
    errors: tuple[str, ...]
    stage_order: tuple[str, ...]


@dataclass(frozen=True)
class RunResult:
    status: str
    next_stage: str | None
    ledger_path: Path


_ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _safe_path(root: Path, value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise HarnessConfigError(f"invalid_path:{field}")
    candidate = Path(value)
    if candidate.is_absolute():
        raise HarnessConfigError(f"outside_repository:{field}:{value}")
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise HarnessConfigError(f"outside_repository:{field}:{value}") from exc
    return candidate.as_posix()


def _require_string(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise HarnessConfigError(f"invalid_string:{key}")
    return value


def _topological_order(stages: tuple[StageSpec, ...]) -> tuple[str, ...]:
    stage_map = {stage.stage_id: stage for stage in stages}
    if len(stage_map) != len(stages):
        raise HarnessConfigError("duplicate_stage_id")
    for stage in stages:
        unknown = set(stage.depends_on) - set(stage_map)
        if unknown:
            raise HarnessConfigError(f"unknown_dependency:{stage.stage_id}:{','.join(sorted(unknown))}")
        if stage.stage_id in stage.depends_on:
            raise HarnessConfigError(f"self_dependency:{stage.stage_id}")
    order: list[str] = []
    remaining = {stage.stage_id: set(stage.depends_on) for stage in stages}
    declared = [stage.stage_id for stage in stages]
    while remaining:
        ready = [stage_id for stage_id in declared if stage_id in remaining and not remaining[stage_id]]
        if not ready:
            raise HarnessConfigError("dependency_cycle")
        for stage_id in ready:
            order.append(stage_id)
            remaining.pop(stage_id)
            for dependencies in remaining.values():
                dependencies.discard(stage_id)
    return tuple(order)


def load_registry(path: Path | str, *, root: Path | str | None = None) -> PipelineRegistry:
    registry_path = Path(path).resolve()
    repository_root = Path(root).resolve() if root is not None else Path.cwd().resolve()
    try:
        registry_path.relative_to(repository_root)
    except ValueError as exc:
        raise HarnessConfigError(f"outside_repository:registry:{registry_path}") from exc
    try:
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HarnessConfigError(f"invalid_registry:{exc}") from exc
    if not isinstance(raw, dict) or raw.get("schema_version") != 1:
        raise HarnessConfigError("unsupported_schema_version")

    pipeline_id = _require_string(raw, "pipeline_id")
    edition = _require_string(raw, "edition")
    if not _ID.fullmatch(pipeline_id) or not _ID.fullmatch(edition):
        raise HarnessConfigError("invalid_pipeline_identity")
    plan = _safe_path(repository_root, raw.get("plan"), "plan")
    spec = _safe_path(repository_root, raw.get("spec"), "spec")
    ledger = _safe_path(repository_root, raw.get("ledger"), "ledger")
    lock = _safe_path(repository_root, raw.get("lock"), "lock")
    logs = _safe_path(repository_root, raw.get("logs"), "logs")
    for required in (plan, spec):
        if not (repository_root / required).is_file():
            raise HarnessConfigError(f"missing_identity_file:{required}")

    pinned_raw = raw.get("pinned_inputs")
    if not isinstance(pinned_raw, dict):
        raise HarnessConfigError("invalid_pinned_inputs")
    pinned: list[tuple[str, str]] = []
    for name, digest in pinned_raw.items():
        safe_name = _safe_path(repository_root, name, "pinned_input")
        if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
            raise HarnessConfigError(f"invalid_pinned_sha256:{safe_name}")
        pinned.append((safe_name, digest))

    stages_raw = raw.get("stages")
    if not isinstance(stages_raw, list) or not stages_raw:
        raise HarnessConfigError("invalid_stages")
    stages: list[StageSpec] = []
    for item in stages_raw:
        if not isinstance(item, dict):
            raise HarnessConfigError("invalid_stage")
        stage_id = _require_string(item, "id")
        if not _ID.fullmatch(stage_id):
            raise HarnessConfigError(f"invalid_stage_id:{stage_id}")
        dependencies = item.get("depends_on")
        command = item.get("command")
        pass_gates = item.get("pass_gates")
        outputs = item.get("outputs")
        timeout = item.get("timeout_seconds")
        if not isinstance(dependencies, list) or not all(isinstance(value, str) and _ID.fullmatch(value) for value in dependencies):
            raise HarnessConfigError(f"invalid_dependencies:{stage_id}")
        if not isinstance(command, list) or not command or not all(isinstance(value, str) and value for value in command):
            raise HarnessConfigError(f"invalid_command:{stage_id}")
        if command[0] != "{python}":
            raise HarnessConfigError(f"unsafe_executable:{stage_id}")
        if "env" in item:
            raise HarnessConfigError(f"stage_environment_not_allowed:{stage_id}")
        if len(command) < 2 or not command[1].endswith(".py"):
            raise HarnessConfigError(f"invalid_stage_script:{stage_id}")
        normalized_command = list(command)
        normalized_command[1] = _safe_path(repository_root, command[1], f"stage_script:{stage_id}")
        if normalized_command.count("{execution_id}") != 1:
            raise HarnessConfigError(f"missing_execution_id_placeholder:{stage_id}")
        if not isinstance(pass_gates, list) or not pass_gates or not all(isinstance(value, str) and value.startswith("PASS_") for value in pass_gates):
            raise HarnessConfigError(f"invalid_pass_gates:{stage_id}")
        if not isinstance(outputs, list) or not outputs:
            raise HarnessConfigError(f"invalid_outputs:{stage_id}")
        safe_outputs = tuple(_safe_path(repository_root, value, f"output:{stage_id}") for value in outputs)
        gate_path = _safe_path(repository_root, item.get("gate_path"), f"gate:{stage_id}")
        if gate_path not in safe_outputs:
            raise HarnessConfigError(f"gate_not_declared_output:{stage_id}")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise HarnessConfigError(f"invalid_timeout:{stage_id}")
        stages.append(StageSpec(stage_id, tuple(dependencies), tuple(normalized_command), gate_path,
                                tuple(pass_gates), safe_outputs, float(timeout)))
    stage_tuple = tuple(stages)
    _topological_order(stage_tuple)
    return PipelineRegistry(
        path=registry_path,
        root=repository_root,
        schema_version=1,
        pipeline_id=pipeline_id,
        edition=edition,
        plan=plan,
        spec=spec,
        ledger=ledger,
        lock=lock,
        logs=logs,
        pinned_inputs=tuple(sorted(pinned)),
        stages=stage_tuple,
        registry_sha256=sha256_file(registry_path),
        plan_sha256=sha256_file(repository_root / plan),
        spec_sha256=sha256_file(repository_root / spec),
    )


def atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
            temporary = Path(handle.name)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def _atomic_write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
            temporary = Path(handle.name)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


class FileLock:
    """Non-blocking one-byte advisory lock that works on Windows and POSIX."""

    def __init__(self, path: Path):
        self.path = path
        self._handle: Any | None = None

    def __enter__(self) -> "FileLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = self.path.open("a+b")
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            handle.close()
            raise HarnessBusy(f"pipeline_locked:{self.path}") from exc
        self._handle = handle
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if self._handle is None:
            return
        self._handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self._handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self._handle.fileno(), fcntl.LOCK_UN)
        finally:
            self._handle.close()
            self._handle = None


class PipelineHarness:
    def __init__(self, registry: PipelineRegistry):
        self.registry = registry

    @property
    def ledger_path(self) -> Path:
        return self.registry.root / self.registry.ledger

    def _identity(self) -> dict[str, Any]:
        return {
            "schema_version": self.registry.schema_version,
            "pipeline_id": self.registry.pipeline_id,
            "edition": self.registry.edition,
            "registry_sha256": self.registry.registry_sha256,
            "plan_sha256": self.registry.plan_sha256,
            "spec_sha256": self.registry.spec_sha256,
            "pinned_inputs": dict(self.registry.pinned_inputs),
        }

    def _pinned_errors(self) -> list[str]:
        errors: list[str] = []
        for relative, expected in self.registry.pinned_inputs:
            path = self.registry.root / relative
            if not path.is_file():
                errors.append(f"missing_pinned_input:{relative}")
            elif sha256_file(path) != expected:
                errors.append(f"pinned_input_changed:{relative}")
        return errors

    def _identity_file_errors(self) -> list[str]:
        checks = (
            (self.registry.path, self.registry.registry_sha256, "registry"),
            (self.registry.root / self.registry.plan, self.registry.plan_sha256, "plan"),
            (self.registry.root / self.registry.spec, self.registry.spec_sha256, "spec"),
        )
        errors: list[str] = []
        for path, expected, label in checks:
            if not path.is_file():
                errors.append(f"missing_identity_file:{label}:{path}")
            elif sha256_file(path) != expected:
                errors.append(f"identity_file_changed:{label}:{path}")
        return errors

    def _implementation_errors(self) -> list[str]:
        errors: list[str] = []
        for stage in self.registry.stages:
            error = self._stage_implementation_error(stage)
            if error:
                errors.append(error)
        return errors

    def _stage_implementation_error(self, stage: StageSpec) -> str | None:
        if len(stage.command) >= 2 and stage.command[1].endswith(".py"):
            script = self.registry.root / stage.command[1]
            if not script.is_file():
                return f"missing_stage_implementation:{stage.stage_id}:{stage.command[1]}"
        return None

    def validate(self) -> ValidationResult:
        errors = self._pinned_errors() + self._implementation_errors()
        status = "PASS_HARNESS_PREFLIGHT"
        if any(error.startswith(("missing_pinned_input", "pinned_input_changed")) for error in errors):
            status = "STOP_SOURCE_INTEGRITY"
        elif errors:
            status = "STOP_NOT_MET_STAGE_IMPLEMENTATION"
        return ValidationResult(status, tuple(errors), _topological_order(self.registry.stages))

    def _new_ledger(self) -> dict[str, Any]:
        return {
            "identity": self._identity(),
            "status": "READY",
            "created_at": time.time(),
            "updated_at": time.time(),
            "stages": {},
            "next_stage": _topological_order(self.registry.stages)[0],
        }

    def _load_ledger(self) -> dict[str, Any]:
        try:
            data = json.loads(self.ledger_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise HarnessError(f"invalid_ledger:{exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("stages"), dict):
            raise HarnessError("invalid_ledger_shape")
        return data

    def _write_ledger(self, ledger: dict[str, Any]) -> None:
        ledger["updated_at"] = time.time()
        atomic_write_json(self.ledger_path, ledger)

    def _result(self, ledger: dict[str, Any]) -> RunResult:
        return RunResult(str(ledger["status"]), ledger.get("next_stage"), self.ledger_path)

    def status(self) -> dict[str, Any]:
        validation = self.validate()
        if not self.ledger_path.exists():
            return {
                "pipeline_id": self.registry.pipeline_id,
                "edition": self.registry.edition,
                "status": validation.status,
                "errors": list(validation.errors),
                "next_stage": validation.stage_order[0] if validation.stage_order else None,
                "ledger": self.registry.ledger,
            }
        ledger = self._load_ledger()
        return {
            "pipeline_id": self.registry.pipeline_id,
            "edition": self.registry.edition,
            "status": ledger.get("status"),
            "next_stage": ledger.get("next_stage"),
            "ledger": self.registry.ledger,
            "identity_matches": ledger.get("identity") == self._identity(),
            "preflight_status": validation.status,
            "preflight_errors": list(validation.errors),
        }

    def _expanded_command(self, stage: StageSpec, execution_id: str) -> list[str]:
        return [value.replace("{python}", sys.executable).replace("{root}", str(self.registry.root))
                .replace("{execution_id}", execution_id)
                for value in stage.command]

    def _stage_script_sha256(self, stage: StageSpec) -> str:
        return sha256_file(self.registry.root / stage.command[1])

    def _artifact_hashes(self, stage: StageSpec) -> tuple[dict[str, str], list[str]]:
        hashes: dict[str, str] = {}
        missing: list[str] = []
        for relative in stage.outputs:
            path = self.registry.root / relative
            if not path.is_file():
                missing.append(relative)
            else:
                hashes[relative] = sha256_file(path)
        return hashes, missing

    def _passed_artifacts_are_current(self, stage: StageSpec, state: dict[str, Any]) -> bool:
        recorded = state.get("artifact_sha256")
        if not isinstance(recorded, dict):
            return False
        current, missing = self._artifact_hashes(stage)
        return not missing and current == recorded

    def run(self, *, resume: bool, max_stages: int | None = None) -> RunResult:
        if max_stages is not None and (isinstance(max_stages, bool) or max_stages < 1):
            raise HarnessConfigError("invalid_max_stages")
        with FileLock(self.registry.root / self.registry.lock):
            if resume:
                if not self.ledger_path.exists():
                    ledger = self._new_ledger()
                    ledger.update(status="STOP_NOT_MET_NO_LEDGER", next_stage=None)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                ledger = self._load_ledger()
                if ledger.get("identity") != self._identity():
                    ledger.update(status="STOP_CONFIG_CHANGED", next_stage=None)
                    self._write_ledger(ledger)
                    return self._result(ledger)
            else:
                if self.ledger_path.exists():
                    ledger = self._load_ledger()
                    if ledger.get("identity") == self._identity():
                        ledger.update(status="STOP_NOT_MET_LEDGER_EXISTS", next_stage=ledger.get("next_stage"))
                        self._write_ledger(ledger)
                        return self._result(ledger)
                    ledger.update(status="STOP_CONFIG_CHANGED", next_stage=None)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                ledger = self._new_ledger()
                self._write_ledger(ledger)

            identity_errors = self._identity_file_errors()
            if identity_errors:
                ledger.update(status="STOP_CONFIG_CHANGED", blocker_errors=identity_errors, next_stage=None)
                self._write_ledger(ledger)
                return self._result(ledger)
            pinned_errors = self._pinned_errors()
            if pinned_errors:
                ledger.update(status="STOP_SOURCE_INTEGRITY", blocker_errors=pinned_errors, next_stage=None)
                self._write_ledger(ledger)
                return self._result(ledger)

            stage_order = _topological_order(self.registry.stages)
            completed_this_call = 0
            stage_map = self.registry.stage_map
            for index, stage_id in enumerate(stage_order):
                stage = stage_map[stage_id]
                state = ledger["stages"].get(stage_id, {})
                if state.get("status") == "PASS":
                    implementation_error = self._stage_implementation_error(stage)
                    if implementation_error or state.get("implementation_sha256") != self._stage_script_sha256(stage):
                        errors = [implementation_error] if implementation_error else [f"stage_implementation_changed:{stage_id}"]
                        ledger.update(status="STOP_IMPLEMENTATION_INTEGRITY",
                                      blocker_errors=errors, next_stage=stage_id)
                        self._write_ledger(ledger)
                        return self._result(ledger)
                    if not self._passed_artifacts_are_current(stage, state):
                        ledger.update(status="STOP_ARTIFACT_INTEGRITY", next_stage=stage_id)
                        self._write_ledger(ledger)
                        return self._result(ledger)
                    continue
                if state.get("status") == "RUNNING":
                    ledger.update(status="STOP_NOT_MET_INTERRUPTED_ATTEMPT", next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                implementation_error = self._stage_implementation_error(stage)
                if implementation_error:
                    ledger.update(status="STOP_NOT_MET_STAGE_IMPLEMENTATION",
                                  blocker_errors=[implementation_error], next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                if not all(ledger["stages"].get(dependency, {}).get("status") == "PASS" for dependency in stage.depends_on):
                    ledger.update(status="STOP_NOT_MET_DEPENDENCY", next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)

                attempts = list(state.get("attempts", []))
                attempt_number = len(attempts) + 1
                execution_id = uuid.uuid4().hex
                log_relative = f"{self.registry.logs}/{stage_id}-attempt-{attempt_number}.log"
                log_path = self.registry.root / log_relative
                command = self._expanded_command(stage, execution_id)
                started = time.time()
                implementation_sha256 = self._stage_script_sha256(stage)
                attempt = {
                    "attempt": attempt_number,
                    "execution_id": execution_id,
                    "command": command,
                    "started_at": started,
                    "finished_at": None,
                    "returncode": None,
                    "timed_out": False,
                    "log": log_relative,
                }
                attempts.append(attempt)
                state = {"status": "RUNNING", "attempts": attempts,
                         "implementation_sha256": implementation_sha256}
                ledger["stages"][stage_id] = state
                ledger.update(status="RUNNING", next_stage=stage_id)
                self._write_ledger(ledger)
                try:
                    process = subprocess.run(
                        command,
                        cwd=self.registry.root,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=stage.timeout_seconds,
                        shell=False,
                        check=False,
                    )
                    stdout, stderr, returncode = process.stdout, process.stderr, process.returncode
                    timed_out = False
                except subprocess.TimeoutExpired as exc:
                    stdout = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
                    stderr = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
                    returncode = None
                    timed_out = True
                _atomic_write_text(log_path, f"COMMAND: {json.dumps(command, ensure_ascii=False)}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}\n")
                attempt.update(finished_at=time.time(), returncode=returncode, timed_out=timed_out)
                if timed_out:
                    state["status"] = "STOP_NOT_MET_TIMEOUT"
                    ledger.update(status=state["status"], next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                if returncode != 0:
                    state["status"] = "STOP_NOT_MET_STAGE_FAILED"
                    ledger.update(status=state["status"], next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                identity_errors = self._identity_file_errors()
                if identity_errors:
                    state.update(status="STOP_CONFIG_CHANGED", errors=identity_errors)
                    ledger.update(status=state["status"], blocker_errors=identity_errors, next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                if self._stage_script_sha256(stage) != implementation_sha256:
                    state.update(status="STOP_IMPLEMENTATION_INTEGRITY",
                                 errors=[f"stage_implementation_changed_during_run:{stage_id}"])
                    ledger.update(status=state["status"], blocker_errors=state["errors"], next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                pinned_errors = self._pinned_errors()
                if pinned_errors:
                    state.update(status="STOP_SOURCE_INTEGRITY", errors=pinned_errors)
                    ledger.update(status=state["status"], blocker_errors=pinned_errors, next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                artifact_hashes, missing = self._artifact_hashes(stage)
                if missing:
                    state.update(status="STOP_NOT_MET_OUTPUT", errors=[f"missing_output:{value}" for value in missing])
                    ledger.update(status=state["status"], next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                try:
                    gate = json.loads((self.registry.root / stage.gate_path).read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as exc:
                    gate = {"gate": None, "error": str(exc)}
                if (isinstance(gate, dict) and isinstance(gate.get("gate"), str)
                        and gate["gate"].startswith("STOP_NOT_MET_")
                        and gate.get("execution_id") == execution_id):
                    state.update(status=gate["gate"], gate=gate["gate"],
                                 metrics=gate.get("metrics", {}),
                                 artifact_sha256=artifact_hashes)
                    ledger.update(status=state["status"], next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                if not isinstance(gate, dict) or gate.get("gate") not in stage.pass_gates:
                    state.update(status="STOP_NOT_MET_GATE", gate=gate.get("gate") if isinstance(gate, dict) else None,
                                 artifact_sha256=artifact_hashes)
                    ledger.update(status=state["status"], next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                if gate.get("execution_id") != execution_id:
                    state.update(status="STOP_NOT_MET_GATE_PROVENANCE", gate=gate.get("gate"),
                                 artifact_sha256=artifact_hashes,
                                 errors=["gate_execution_id_mismatch"])
                    ledger.update(status=state["status"], next_stage=stage_id)
                    self._write_ledger(ledger)
                    return self._result(ledger)
                state.update(status="PASS", gate=gate["gate"], metrics=gate.get("metrics", {}),
                             artifact_sha256=artifact_hashes, completed_at=time.time())
                completed_this_call += 1
                next_stage = stage_order[index + 1] if index + 1 < len(stage_order) else None
                ledger.update(status="RUNNING" if next_stage else "PASS_PIPELINE", next_stage=next_stage)
                self._write_ledger(ledger)
                if max_stages is not None and completed_this_call >= max_stages and next_stage is not None:
                    ledger.update(status="PAUSED_MAX_STAGES", next_stage=next_stage)
                    self._write_ledger(ledger)
                    return self._result(ledger)

            ledger.update(status="PASS_PIPELINE", next_stage=None)
            self._write_ledger(ledger)
            return self._result(ledger)
