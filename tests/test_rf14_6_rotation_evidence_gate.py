from traffic_eval.gates.rf14_6_rotation_evidence_gate import REQUIRED_FAMILIES, PASS, INCOMPLETE, BLOCKED, decide
def row(f): return {"credential_family":f,"old_credential_fingerprint_hash":"sha256:"+"a"*64,"new_credential_fingerprint_hash":"sha256:"+"b"*64,"rotated_at":"2026-07-10T00:00:00Z","revoked_old":True,"verified_new_works":True,"verified_old_rejected":True,"evidence_source":"manual_attestation","evidence_owner":"owner"}
def test_rotation_requires_all_families(): assert decide([],[])[0]==INCOMPLETE
def test_rotation_passes_fingerprint_only_evidence(): assert decide([row(x) for x in REQUIRED_FAMILIES],[])[0]==PASS
def test_rotation_blocks_secret_field(): assert decide([row(x) for x in REQUIRED_FAMILIES],[{"raw_secret":"x"}])[0]==BLOCKED
