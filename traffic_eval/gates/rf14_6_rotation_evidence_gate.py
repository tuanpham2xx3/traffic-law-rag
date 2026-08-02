"""RF14.6 fingerprint-only credential-rotation evidence gate."""
from __future__ import annotations
import argparse, json, re
from pathlib import Path
from typing import Any, Mapping
from traffic_eval.gates.rf14_6_common import BASE_DIR, load, save, sensitive_fields, write_decision

REQUIRED_FAMILIES = ("supabase_service_role", "supabase_anon_or_publishable", "supabase_jwt_secret_if_used", "supabase_db_password", "gemini_google_api_key", "telegram_bot_token", "r2_access_key_id", "r2_secret_access_key", "jwt_secret", "encryption_key", "provider_api_keys")
PASS="rf14_6_rotation_evidence_pass"; INCOMPLETE="rf14_6_rotation_incomplete"; BLOCKED="rf14_6_rotation_blocked_secret_leak"
HASH=re.compile(r"^sha256:[a-f0-9]{64}$")

def decide(records: Any, payloads: list[Any]) -> tuple[str,list[str]]:
    leaks=sorted({field for item in payloads for field in sensitive_fields(item)})
    if leaks: return BLOCKED,[f"sensitive_artifact_field:{x}" for x in leaks]
    rows={str(x.get("credential_family")):x for x in records if isinstance(x,Mapping)} if isinstance(records,list) else {}
    errors=[]
    for family in REQUIRED_FAMILIES:
        row=rows.get(family)
        if not row: errors.append(f"missing:{family}"); continue
        for field in ("old_credential_fingerprint_hash","new_credential_fingerprint_hash","rotated_at","revoked_old","verified_new_works","verified_old_rejected","evidence_source","evidence_owner"):
            if field not in row: errors.append(f"missing:{family}:{field}")
        if not HASH.fullmatch(str(row.get("old_credential_fingerprint_hash",""))) or not HASH.fullmatch(str(row.get("new_credential_fingerprint_hash",""))): errors.append(f"invalid_fingerprint:{family}")
        if row.get("old_credential_fingerprint_hash")==row.get("new_credential_fingerprint_hash"): errors.append(f"fingerprint_unchanged:{family}")
        if not all(row.get(x) is True for x in ("revoked_old","verified_new_works","verified_old_rejected")): errors.append(f"verification_incomplete:{family}")
    return (INCOMPLETE,errors) if errors else (PASS,["all_required_families_rotated_and_verified"])

def build_report(out_dir:Path=BASE_DIR, initialize:bool=False)->dict[str,Any]:
    evidence_path=out_dir/"rotation_evidence/credential_rotation_evidence.json"
    if initialize and not evidence_path.exists(): save(evidence_path,{"credential_rotations":[],"credential_values_stored":False})
    evidence=load(evidence_path); decision,reasons=decide(evidence.get("credential_rotations"),[evidence])
    report={"campaign":"RF14.6.A-B","decision":decision,"reasons":reasons,"production_enabled_by_gate":False,"evidence_path":str(evidence_path)}
    write_decision(out_dir/"rotation_evidence/rotation_evidence_decision", "RF14.6 Rotation Evidence",report); return report
def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument("--out-dir",type=Path,default=BASE_DIR);p.add_argument("--initialize",action="store_true");p.add_argument("--ci",action="store_true");a=p.parse_args(argv);r=build_report(a.out_dir,a.initialize);print(json.dumps({"decision":r["decision"]}));return 0 if not a.ci or r["decision"]==PASS else 1
if __name__=="__main__": raise SystemExit(main())
