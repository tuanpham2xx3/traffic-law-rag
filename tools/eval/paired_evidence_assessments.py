"""One-request paired reviews, regenerated from an external reconstruction context.

The caller authenticates the corpus pin. This module checks membership in that
supplied mapping; it cannot authenticate the mapping's filesystem origin.
"""
from copy import deepcopy
from dataclasses import dataclass
from traffic_rag.runtime.evidence_augmentation import canonical_digest, canonical_json, validate_augmentation_sidecar
from traffic_rag.runtime.semantic_coverage import CoverageContractError
from tools.eval.calibrated_assessments import make_stage_input_v2, validate_stage_result_v2

VERSION = 'calibrated-paired-assessments-shadow-v2'
MAX_PAIRED_OUTPUT_CHARACTERS = 200_512
MAX_PAIRED_OUTPUT_BYTES = 802_048
# Transport ceilings only. No claim of fitting the 3,072-token worker budget.


@dataclass(frozen=True)
class PairedReconstructionContext:
    case: dict
    prior: dict
    raw_sidecar: dict
    corpus_by_id: dict
    corpus_sha256: str


def _keys(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise CoverageContractError('paired_schema')


def _augmentation(context):
    if not isinstance(context, PairedReconstructionContext):
        raise CoverageContractError('paired_trusted_context')
    if (not isinstance(context.case, dict) or 'id' not in context.case or 'original_sources' not in context.case
            or not isinstance(context.prior, dict)
            or not set(context.prior) <= {'partition', 'obligations', 'independent_intents'}):
        raise CoverageContractError('paired_context_schema')
    return validate_augmentation_sidecar(context.raw_sidecar, case_id=context.case['id'],
        original_sources=context.case['original_sources'], corpus_by_id=context.corpus_by_id,
        corpus_sha256=context.corpus_sha256)


def make_paired_stage_input_v2(stage, case, prior, validated_augmentation, *, trusted_context):
    if not isinstance(stage, str) or stage not in ('support', 'coverage'):
        raise CoverageContractError('paired_stage')
    canonical_json({'case': case, 'prior': prior, 'augmentation': validated_augmentation})
    rebuilt = _augmentation(trusted_context)
    if (canonical_json(case) != canonical_json(trusted_context.case)
            or canonical_json(prior) != canonical_json(trusted_context.prior)
            or canonical_json(validated_augmentation) != canonical_json(rebuilt)):
        raise CoverageContractError('paired_reconstruction_drift')
    original = make_stage_input_v2(stage, case, prior, rebuilt['original_pack'])
    delta = [cid for cid in rebuilt['augmented_pack']['accepted_additions'] if cid not in case['actual_citations']]
    augmented = make_stage_input_v2(stage, case, prior, rebuilt['augmented_pack'],
        candidate_citations=deepcopy(case['actual_citations']) + delta)
    branches = dict(original=original, augmented=augmented)
    packs = dict(original=rebuilt['original_pack'], augmented=rebuilt['augmented_pack'])
    prompt = ('Return exactly one JSON object with original and augmented, each with pack_sha256 and payload. '
        'Review both branches independently. Each branch uses ONLY its own source and citation namespace. '
        'Do not transfer bindings, checks, dependencies, handling or votes across branches. '
        'Candidate citations do not establish support or final rendered citations. '
        + canonical_json({name: {'pack_sha256': rebuilt[name+'_pack_sha256'], 'prompt': branches[name]['prompt']}
                          for name in ('original', 'augmented')}))
    result = dict(version=VERSION, stage=stage, case_id=case['id'], sidecar_sha256=rebuilt['sidecar_sha256'],
        original_pack_sha256=rebuilt['original_pack_sha256'], augmented_pack_sha256=rebuilt['augmented_pack_sha256'],
        citation_delta=delta, packs=packs, branches=branches, prompt=prompt,
        shadow_only=True, may_override_guard=False)
    result['input_sha256'] = canonical_digest(result)
    return deepcopy(result)


def validate_paired_stage_input_v2(stage, inputs, *, trusted_context):
    canonical_json(inputs)
    augmentation = _augmentation(trusted_context)
    rebuilt = make_paired_stage_input_v2(stage, trusted_context.case, trusted_context.prior,
        augmentation, trusted_context=trusted_context)
    if canonical_json(inputs) != canonical_json(rebuilt):
        raise CoverageContractError('paired_input_drift')
    return rebuilt


def validate_paired_stage_result_v2(stage, payload, inputs, *, trusted_context):
    inputs = validate_paired_stage_input_v2(stage, inputs, trusted_context=trusted_context)
    wire = canonical_json(payload)
    if len(wire) > MAX_PAIRED_OUTPUT_CHARACTERS or len(wire.encode('utf-8')) > MAX_PAIRED_OUTPUT_BYTES:
        raise CoverageContractError('paired_output_budget')
    _keys(payload, ('original', 'augmented'))
    branches = {}
    for name in ('original', 'augmented'):
        row = payload[name]
        _keys(row, ('pack_sha256', 'payload'))
        if row['pack_sha256'] != inputs[name+'_pack_sha256']:
            raise CoverageContractError('paired_pack_binding')
        assessment = validate_stage_result_v2(stage, row['payload'], inputs['branches'][name])
        branches[name] = dict(pack_sha256=row['pack_sha256'], assessment=assessment)
    result = {k: deepcopy(inputs[k]) for k in ('version', 'stage', 'case_id', 'input_sha256',
        'sidecar_sha256', 'original_pack_sha256', 'augmented_pack_sha256', 'citation_delta',
        'shadow_only', 'may_override_guard')}
    result['branches'] = branches
    result['result_sha256'] = canonical_digest(result)
    return deepcopy(result)


def revalidate_paired_stage_result_v2(stage, saved_result, payload, inputs, *, trusted_context):
    """Compare the complete persisted result with a corpus-bound reconstruction."""
    result = validate_paired_stage_result_v2(stage, payload, inputs, trusted_context=trusted_context)
    if canonical_json(saved_result) != canonical_json(result):
        raise CoverageContractError('paired_result_drift')
    return result
