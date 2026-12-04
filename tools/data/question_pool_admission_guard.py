"""Pinned source-only prerequisite for new exports; never grants TRAIN approval."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

FOLDER = Path("reports/question-pool-source-coverage-risk-closure-v1")
PINS = {
    "source-block-ledger.jsonl": "11c3ab6fc02d6430942daeca0d806423be22c28c527212e4c3f5f9cdea2fb06a",
    "dataset-source-eligible138.jsonl": "626b98fcabef072666142aa6ba3c9cbb3b81e7d42f964dff5f8c0876380a6163",
    "source-input-verification.json": "0ba333cfdc6bdb68299b99e553faec4f5f03661ae60c190c7a0f6a2c82f97404",
}
STATUSES = {"reconciled_inherited_train_component", "verified_inherited_train_component"}
ROLES = {"train", "validation", "test", "negative", "admission"}


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class SourceGate:
    def __init__(self, root):
        self.root = Path(root).resolve()
        folder = self.root / FOLDER
        for name, expected in PINS.items():
            if _sha(folder / name) != expected:
                raise ValueError("source_gate_artifact_hash_mismatch:" + name)
        checks = json.loads((folder / "source-input-verification.json").read_text(encoding="utf-8"))
        if len(checks) != 208:
            raise ValueError("source_gate_registry_inventory_changed")
        for check in checks:
            path = Path(check["path"])
            # Exact paths are authenticated by the pinned verification-file hash.
            # The approved tokenizer lives in GP-corpus-clean-v2 outside this repo.
            if _sha(path) != check["expected"]:
                raise ValueError("source_gate_current_registry_drift:" + str(path))
        blocked = [json.loads(line) for line in (folder / "source-block-ledger.jsonl").read_text(encoding="utf-8").splitlines()]
        eligible = [json.loads(line) for line in (folder / "dataset-source-eligible138.jsonl").read_text(encoding="utf-8").splitlines()]
        self.blocked_ids = {row["id"] for row in blocked}
        self.blocked_families = {row["canonical_family"] for row in blocked}
        self.eligible = {row["id"]: row for row in eligible}
        if (len(blocked), len(self.blocked_ids), len(self.blocked_families), len(eligible), len(self.eligible)) != (40, 40, 10, 138, 138):
            raise ValueError("source_gate_inventory_mismatch")
        self.chunks = {}
        for row in eligible:
            self._validate_proof(row)
            for decision in row["latest_admission_family_decisions"]:
                self.chunks[decision["chunk_id"]] = decision

    def _validate_proof(self, row):
        if row.get("id") in self.blocked_ids or row.get("canonical_family") in self.blocked_families:
            raise ValueError("source_quarantined_id_or_family")
        if row.get("split_status") not in STATUSES:
            raise ValueError("source_status_unverified")
        if row.get("source_block_ledger_sha256") != PINS["source-block-ledger.jsonl"]:
            raise ValueError("source_block_ledger_binding_mismatch")
        if row.get("positive_runtime384_recomputed") is not True or row.get("positive_quote_visibility_recomputed") is not True:
            raise ValueError("source_token_proof_unverified")
        if row.get("direct_gold_registry_match") is not False or row.get("protected_component_matches") != []:
            raise ValueError("source_protected_or_unverified")
        witnesses = row.get("split_witnesses")
        decisions = row.get("latest_admission_family_decisions")
        if not isinstance(witnesses, list) or not witnesses or not isinstance(decisions, list) or not decisions:
            raise ValueError("source_group_missing")
        for witness in witnesses:
            if witness.get("status") not in STATUSES or not (witness.get("proposed_source_group") or witness.get("claimed_group")):
                raise ValueError("source_group_unverified")

    @staticmethod
    def _train_proof(row):
        for witness in row["split_witnesses"]:
            matches = [d for d in row["latest_admission_family_decisions"] if d.get("chunk_id") == witness.get("chunk_id")]
            if len(matches) != 1 or matches[0].get("train_admitted") is not True or matches[0].get("split") != "train" or not (matches[0].get("source_group_id") or matches[0].get("component_id")):
                return False
        return True

    def require(self, row, role="admission", sources=None):
        """Return a source prerequisite receipt or raise; callers still run label gates.

        `row` is the exact eligible138 source proof, or a projection containing its
        ID, family, fact_revision_sha256 and positive_packet_sha256. Additional
        passage sources require exact current admitted chunk IDs; unknown is blocked.
        """
        if role not in ROLES:
            raise ValueError("source_role_unknown")
        if row.get("id") in self.blocked_ids or row.get("canonical_family") in self.blocked_families:
            raise ValueError("source_quarantined_id_or_family")
        proof = self.eligible.get(row.get("id"))
        if proof is None:
            raise ValueError("source_id_unknown")
        for key in ("canonical_family", "fact_revision_sha256", "positive_packet_sha256"):
            if not row.get(key) or row[key] != proof[key]:
                raise ValueError("source_revision_mismatch:" + key)
        # Validate supplied proof fields too; do not allow stale/false flags to hide
        # behind the recognized ID. Minimal projections inherit the pinned proof.
        merged = {**proof, **row}
        self._validate_proof(merged)
        for key in proof.keys() & row.keys():
            if row[key] != proof[key]:
                raise ValueError("source_proof_metadata_mismatch:" + key)
        if role == "negative" and not sources:
            raise ValueError("source_negative_candidate_missing")
        for source in sources or ():
            family = source.get("canonical_family")
            if source.get("id") in self.blocked_ids or family in self.blocked_families:
                raise ValueError("source_quarantined_id_or_family")
            chunk = self.chunks.get(source.get("chunk_id"))
            if chunk is None or not family or chunk.get("canonical_family") != family:
                raise ValueError("source_candidate_unknown")
            # A TRAIN split label alone is not proof of admission. In the current
            # source inventory many rows are assigned `split=train` while their
            # exact `train_admitted` flag is false; accepting those as negative
            # candidates would bypass the admission boundary.
            if chunk.get("train_admitted") is not True or chunk.get("split") != "train" or not (chunk.get("source_group_id") or chunk.get("component_id")):
                raise ValueError("source_candidate_unverified")
            claimed = source.get("source_group_id", source.get("source_group"))
            if claimed is not None and claimed != (chunk.get("source_group_id") or chunk.get("component_id")):
                raise ValueError("source_candidate_group_mismatch")
        return {"id": proof["id"], "role": role, "source_prerequisite_pass": True,
                "source_block_ledger_sha256": PINS["source-block-ledger.jsonl"],
                "eligible_source_inventory_sha256": PINS["dataset-source-eligible138.jsonl"],
                "current_exact_witness_train_admitted": self._train_proof(proof),
                "independent_admission_contract_required": True,
                "registry_inputs_rehashed": 208, "train_admitted": False,
                "label_token_split_final_gate_pass": False}


def load_source_gate(root):
    return SourceGate(root)


COVERAGE_LEDGER = "coverage-final-unit-ledger.jsonl"
COVERAGE_PIN = "7e54967f27d06fa291af00c217019996e200b71186c49fd9113e960e7af3e432"


class CoverageGate:
    """Contain unreviewed coverage and keep semantic review separate from admission."""
    def __init__(self, root):
        path = Path(root) / FOLDER / COVERAGE_LEDGER
        if _sha(path) != COVERAGE_PIN:
            raise ValueError("coverage_ledger_hash_mismatch")
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.units = {}
        for unit in rows:
            uid = unit.get("id")
            if not isinstance(uid, str) or not uid or uid in self.units:
                raise ValueError("coverage_unknown_or_duplicate_id")
            self.units[uid] = unit
        if len(self.units) != 613:
            raise ValueError("coverage_inventory_mismatch")

    def inspect_unit(self, unit):
        """Read-only status receipt; supported units remain unpromoted."""
        proof = self.units.get(unit.get("id"))
        if proof is None:
            raise ValueError("coverage_unit_unknown")
        for key in ("canonical_family", "source_unit_id", "body_sha256", "fact_sha256"):
            if not unit.get(key) or unit[key] != proof.get(key):
                raise ValueError("coverage_revision_mismatch:" + key)
        for key in proof.keys() & unit.keys():
            if unit[key] != proof[key]:
                raise ValueError("coverage_proof_metadata_mismatch:" + key)
        reviewed = proof.get("verdict_effective") == "supported" and proof.get("schema_valid") is True
        if reviewed and _sha(proof["raw"]) != proof.get("raw_sha256"):
            raise ValueError("coverage_raw_hash_mismatch")
        return {"id": proof["id"], "semantic_supported": reviewed,
                "verdict_effective": proof.get("verdict_effective"),
                "coverage_ledger_sha256": COVERAGE_PIN,
                "dataset_eligible": False, "train_admitted": False,
                "independent_admission_contract_required": True}

    def require_unit(self, unit, role="admission"):
        """Reject dataset promotion unless this exact frozen edition authorizes it."""
        if role not in ROLES:
            raise ValueError("source_role_unknown")
        receipt = self.inspect_unit(unit)
        if not receipt["semantic_supported"]:
            raise ValueError("coverage_semantic_unreviewed_or_blocked")
        # All units in this frozen edition explicitly lack dataset admission.
        # A supported proposition is not an admitted query/passage training row.
        raise ValueError("coverage_independent_dataset_admission_missing")


def load_coverage_gate(root):
    return CoverageGate(root)
