"""Offline reference provenance probe, not additional evidence admission or legal support."""
import argparse
import hashlib
import json
from pathlib import Path

from traffic_rag.runtime.source_reference_closure import ClosureLimits, build_source_reference_closure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chunks', type=Path, required=True)
    parser.add_argument('--contracts', type=Path, required=True)
    parser.add_argument('--case-id', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('probe_output_already_exists')
    raw = args.chunks.read_bytes()
    chunks = [json.loads(line) for line in raw.decode('utf-8').splitlines() if line.strip()]
    contracts_raw = args.contracts.read_bytes()
    selected = [c for c in json.loads(contracts_raw.decode('utf-8')) if c['case_id'] == args.case_id]
    if len(selected) != 1:
        raise ValueError('unknown_or_ambiguous_case')
    seeds = [c['chunk_id'] for c in selected[0]['admitted_chunks']]
    result = build_source_reference_closure(chunks, seeds, include_incoming=True,
                                           limits=ClosureLimits())
    result['input_hashes'] = {'corpus': hashlib.sha256(raw).hexdigest(),
                              'contracts': hashlib.sha256(contracts_raw).hexdigest()}
    result['case_id'] = args.case_id
    result['not_admitted_to_answer_context'] = True
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result['metrics']))


if __name__ == '__main__':
    main()
