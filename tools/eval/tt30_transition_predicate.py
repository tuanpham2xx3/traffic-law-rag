"""Offline Article 31 experiment: source-relative eligibility, NOT validity advice.

Dates are strict ISO calendar dates. Printed expiry is inclusive through that
calendar day; no timezone, timestamp, authenticity or current-law claim is made.
Callers supply complete facts (including follow-up facts); no session is mutated.
"""

import re
from datetime import date


COMMENCEMENT = date(2026, 7, 1)
KINDS = frozenset({"inspection_certificate", "inspection_stamp"})


def _calendar_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def evaluate_transition(*, document_kind=None, issued_at=None, expires_at=None,
                        query_date=None, revoked=False, suspended=False,
                        unsafe_or_environmentally_noncompliant=False,
                        lost_or_revoked_software_flag=False,
                        replaced_by_another_certificate=False,
                        failed_inspection=False, illegal_modification=False,
                        improper_issuance=False):
    """Classify only the reviewed prior-issued inspection-document predicate.

    `eligible` never verifies that a document is authentic, presently legally
    usable or unrevoked. False adverse flags mean no asserted adverse fact, not
    proof that a registry was checked. Missing facts yield a general-rule/ask
    action rather than rejection of the conversation.
    """
    def result(status, reason):
        return {
            "status": status, "reason": reason,
            "source_predicate_only": True,
            "status_meaning": "Eligibility for this narrow source-relative experiment only; not_eligible does not establish that a document is legally invalid.",
            "scope": "TT-30-2026-BXD Article31 source-relative only",
            "current_law_admitted": False,
            "individual_validity_verified": False,
            "warning": "TT30 date predicate only; ND89 adverse exclusions and registry state are not independently verified.",
            "action": "explain_general_rule_and_request_facts" if status == "unknown"
                      else "explain_source_relative_result",
            "date_convention": "ISO calendar date; printed expiry inclusive",
        }

    if type(revoked) is not bool or type(suspended) is not bool:
        return result("unknown", "invalid_adverse_status")
    adverse_facts = (unsafe_or_environmentally_noncompliant,
                     lost_or_revoked_software_flag, replaced_by_another_certificate,
                     failed_inspection, illegal_modification, improper_issuance)
    if any(type(value) is not bool for value in adverse_facts):
        return result("unknown", "invalid_adverse_status")
    if document_kind is None:
        return result("unknown", "missing_document_kind")
    if not isinstance(document_kind, str):
        return result("unknown", "invalid_document_kind")
    if document_kind not in KINDS:
        return result("not_eligible", "outside_document_kind")
    if revoked or suspended:
        return result("not_eligible", "individual_revoked_or_suspended")
    if any(adverse_facts):
        return result("not_eligible", "known_individual_adverse_exclusion")
    issued, expiry, query = map(_calendar_date, (issued_at, expires_at, query_date))
    if any(value is None for value in (issued, expiry, query)):
        return result("unknown", "missing_or_invalid_dates")
    if expiry < issued or query < issued:
        return result("unknown", "contradictory_dates")
    if query < COMMENCEMENT:
        return result("not_eligible", "before_commencement")
    if issued >= COMMENCEMENT:
        return result("not_eligible", "not_prior_issued")
    if query > expiry:
        return result("not_eligible", "printed_validity_expired")
    return result("eligible", "prior_issued_within_printed_validity")
