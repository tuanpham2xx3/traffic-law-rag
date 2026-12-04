"""Keep corrected legacy issue counters consistent; frozen v1 stays untouched."""
from traffic_rag.runtime.role_aware_numeric_guard import apply_numeric_roles as apply_v1

VERSION='role-aware-law-title-year-v2-consistent-counters'


def apply_numeric_roles(original, *, answer, citations, admitted_chunks):
    result=apply_v1(original,answer=answer,citations=citations,admitted_chunks=admitted_chunks)
    if result['numeric_role_audit']['numeric_issue_removed']:
        for key in ('unsupported_claim_count','unverified_required_claim_count'):
            if key in result['metrics']:
                result['metrics'][key]=max(0,result['metrics'][key]-1)
    result['role_guard_version']=VERSION
    return result
