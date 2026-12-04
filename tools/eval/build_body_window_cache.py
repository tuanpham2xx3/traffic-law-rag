"""Fresh exact-body E5 windows; create-only prefreeze and encoding, no serving."""
import argparse
import json
from pathlib import Path
import shutil
import time

import numpy as np

from tools.eval import build_dense_channel_cache as base

PROTOCOL = 'reports/body-window-channel-v1/PROTOCOL.md'
OLD_CACHE = 'reports/dense-channel-allocation-v1/cache-v1'
BODY_LIMIT = 384
STRIDE = 320
MAX_WINDOWS = 64
VERSION = 'body-window-e5-preencode-v1'


def tokenized(tokenizer, text, offsets=False, specials=False):
    kwargs = {'add_special_tokens': specials, 'truncation': False,
              'return_attention_mask': False, 'verbose': False}
    if offsets:
        kwargs['return_offsets_mapping'] = True
    return tokenizer(text, **kwargs)


def windows(chunk, tokenizer):
    """Exact original Unicode character slices, all nonwhite characters covered."""
    body = chunk.get('text')
    cid = chunk.get('chunk_id')
    if not isinstance(body, str) or not body.strip() or not isinstance(cid, str) or not cid:
        raise ValueError('source_body_schema')
    if getattr(tokenizer, 'is_fast', False) is not True:
        raise ValueError('fast_tokenizer_required')
    encoded = tokenized(tokenizer, body, offsets=True)
    offsets = encoded.get('offset_mapping', [])
    if not offsets or len(offsets) != len(encoded['input_ids']):
        raise ValueError('body_token_offsets')
    previous = (0, 0)
    for pair in offsets:
        if (len(pair) != 2 or any(type(n) is not int for n in pair) or
                not 0 <= pair[0] < pair[1] <= len(body) or
                pair[0] < previous[0] or pair[1] < previous[1]):
            raise ValueError('body_token_offsets')
        previous = pair
    rows = []
    texts = []
    covered = bytearray(len(body))
    begin = 0
    while begin < len(offsets):
        ordinal = len(rows)
        if ordinal >= MAX_WINDOWS:
            raise ValueError('window_cap_no_tail_discard')
        nominal_stop = min(begin + BODY_LIMIT, len(offsets))
        stop = nominal_stop
        start = 0 if begin == 0 else offsets[begin][0]
        # A sliced leading subword can retokenize to an extra token. Shrink only
        # the original-token end deterministically, never rewrite or truncate.
        while stop > begin:
            end = len(body) if stop == len(offsets) else offsets[stop - 1][1]
            piece = body[start:end]
            count = len(tokenized(tokenizer, piece)['input_ids'])
            formatted = 'passage: ' + piece
            formatted_count = len(tokenized(tokenizer, formatted, specials=True)['input_ids'])
            if count <= BODY_LIMIT and formatted_count <= 512:
                break
            stop -= 1
        else:
            raise ValueError('window_retokenized_limit_no_truncation')
        rows.append({'chunk_id': cid, 'window_ordinal': ordinal, 'start': start, 'end': end,
                     'body_sha256': base.digest(body), 'window_sha256': base.digest(piece),
                     'input_sha256': base.digest(formatted), 'body_token_start': begin,
                     'nominal_body_token_end': nominal_stop, 'body_token_end': stop,
                     'end_shrink_token_count': nominal_stop - stop, 'body_token_count': count,
                     'formatted_token_count': formatted_count})
        texts.append(formatted)
        covered[start:end] = b'\x01' * (end - start)
        if stop == len(offsets):
            break
        begin += STRIDE
    if any(not covered[i] for i, char in enumerate(body) if not char.isspace()):
        raise ValueError('nonwhite_character_coverage_gap')
    return rows, texts


def old_query_proof(cache):
    pin = base.sha(cache / 'preencode-manifest.json')
    m, formatted = base.verify(cache, pin)
    build = base.read(cache / 'build-manifest.json')
    if (build.get('version') != 'fresh-e5-cache-build-v1' or
            build.get('preencode_manifest_sha256') != pin or build.get('old_vector_reuse') is not False or
            build.get('dimension') != 768 or build.get('query_count') != 90 or
            m.get('normalize_embeddings') is not True or m.get('dtype') != 'float32' or
            m.get('max_seq_length') != 512 or m.get('query_prefix') != 'query: '):
        raise ValueError('old_query_provenance')
    if base.sha(cache / 'query-vectors.npy') != build['output_pins'].get('query-vectors.npy'):
        raise ValueError('old_query_vector_drift')
    query_matrix = np.load(cache / 'query-vectors.npy', allow_pickle=False)
    if query_matrix.dtype != np.float32:
        raise ValueError('old_query_dtype')
    base.checked_vectors(query_matrix, 90)
    if m['query_rows'] != formatted[3]:
        raise ValueError('old_query_input_identity')
    return m, {str((cache / name).resolve()): base.sha(cache / name) for name in
               ('preencode-manifest.json', 'build-manifest.json', 'query-vectors.npy')}


def load_tokenizer(model):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(str(model), local_files_only=True, trust_remote_code=False,
                                         use_fast=True)


def sources(root):
    for name, pin in base.BASE_PINS.items():
        if base.sha(root / name) != pin:
            raise ValueError('source_hash_drift')
    chunks = [json.loads(s) for s in (root / base.CORPUS).read_text(encoding='utf-8').splitlines() if s.strip()]
    if len(chunks) != 5613 or len({c['chunk_id'] for c in chunks}) != 5613:
        raise ValueError('parent_inventory')
    return chunks


def construct(chunks, tokenizer):
    rows = []
    inputs = []
    parents = []
    for chunk in chunks:
        local, formatted = windows(chunk, tokenizer)
        indices = []
        for row in local:
            row['window_index'] = len(rows)
            indices.append(len(rows))
            rows.append(row)
        inputs.extend(formatted)
        parents.append({'chunk_id': chunk['chunk_id'], 'body_sha256': base.digest(chunk['text']),
                        'window_indices': indices, 'nonwhite_character_coverage': 1.0})
    return rows, inputs, parents


def prepare(root, destination, old_cache=None, tokenizer_factory=load_tokenizer):
    if destination.exists():
        raise ValueError('immutable_cache_exists')
    root = root.resolve()
    old_cache = (old_cache or root / OLD_CACHE).resolve()
    old, oldpins = old_query_proof(old_cache)
    model = root / base.MODEL_REL
    if base.sha(model / 'model.safetensors') != base.WEIGHT_SHA:
        raise ValueError('model_weight_drift')
    modelpins = {str(p.resolve()): base.sha(p) for p in model.rglob('*') if p.is_file()}
    if modelpins != old['model_pins'] or old['dimension'] != 768:
        raise ValueError('same_model_tokenizer_proof')
    chunks = sources(root)
    tokenizer = tokenizer_factory(model)
    rows, _, parents = construct(chunks, tokenizer)
    code = [Path(__file__), Path(base.__file__), root / 'traffic_eval/retrieval/embedding_vector_ablation.py',
            root / 'traffic_corpus/chunking/bm25.py']
    manifest = {'version': VERSION, 'shadow_only': True, 'promoted': False, 'provider_calls': 0,
                'source_root': str(root), 'old_cache_directory': str(old_cache),
                'input_pins': {**{str((root / n).resolve()): h for n, h in base.BASE_PINS.items()},
                               str((root / PROTOCOL).resolve()): base.sha(root / PROTOCOL)},
                'old_query_cache_pins': oldpins, 'model_pins': modelpins,
                'code_pins': {str(p.resolve()): base.sha(p) for p in code},
                'environment_versions': base.versions(), 'model_directory': str(model.resolve()),
                'model_revision': old['model_revision'], 'dimension': 768, 'max_seq_length': 512,
                'body_token_limit': BODY_LIMIT, 'stride': STRIDE, 'max_windows_per_chunk': MAX_WINDOWS,
                'end_boundary_policy': 'nominal384_shrink_one_original_token_until_limits_then_fixed_grid_until_actual_tail',
                'passage_prefix': 'passage: ', 'dtype': 'float32', 'normalize_embeddings': True,
                'representation': 'exact_original_text_only_no_enriched_metadata_or_accent_fold',
                'window_rows': rows, 'parent_rows': parents, 'query_rows': old['query_rows'],
                'fresh_windows_all': True, 'old_passage_vector_reuse': False,
                'query_vectors_reused_with_exact_input_model_normalization_proof': True,
                'labels_used_for_encoding': False}
    destination.mkdir(parents=True)
    base.write(destination / 'preencode-manifest.json', manifest)
    return {'parents': len(parents), 'windows': len(rows), 'queries_reused': 90,
            'preencode_manifest_sha256': base.sha(destination / 'preencode-manifest.json')}


def verify(destination, manifest_sha, tokenizer_factory=load_tokenizer):
    if base.sha(destination / 'preencode-manifest.json') != manifest_sha:
        raise ValueError('preencode_manifest_drift')
    m = base.read(destination / 'preencode-manifest.json')
    for group in ('input_pins', 'old_query_cache_pins', 'model_pins', 'code_pins'):
        if any(base.sha(Path(p)) != h for p, h in m[group].items()):
            raise ValueError(group + '_drift')
    if m['version'] != VERSION or m['environment_versions'] != base.versions():
        raise ValueError('version_environment_drift')
    policy = (m['dimension'], m['max_seq_length'], m['body_token_limit'], m['stride'],
              m['max_windows_per_chunk'], m['passage_prefix'], m['normalize_embeddings'], m['dtype'])
    if policy != (768, 512, 384, 320, 64, 'passage: ', True, 'float32'):
        raise ValueError('window_policy_drift')
    if m.get('end_boundary_policy') != 'nominal384_shrink_one_original_token_until_limits_then_fixed_grid_until_actual_tail':
        raise ValueError('window_boundary_policy_drift')
    old, _ = old_query_proof(Path(m['old_cache_directory']))
    if old['query_rows'] != m['query_rows'] or old['model_pins'] != m['model_pins']:
        raise ValueError('query_model_identity_drift')
    rows, inputs, parents = construct(sources(Path(m['source_root'])), tokenizer_factory(Path(m['model_directory'])))
    if rows != m['window_rows'] or parents != m['parent_rows']:
        raise ValueError('window_source_offset_drift')
    return m, inputs


def encode(destination, manifest_sha, device='cuda', batch_size=4, model_factory=None,
           tokenizer_factory=load_tokenizer):
    if device not in ('cpu', 'cuda') or type(batch_size) is not int or batch_size != 4:
        raise ValueError('frozen_device_batch_policy')
    outputs = ('window-vectors.npy', 'parent-index.json', 'query-vectors.npy', 'build-manifest.json')
    if any((destination / n).exists() for n in outputs):
        raise ValueError('immutable_encoding_outputs')
    m, inputs = verify(destination, manifest_sha, tokenizer_factory)
    if model_factory is None:
        if device == 'cuda':
            import torch
            if not torch.cuda.is_available():
                raise ValueError('cuda_unavailable_no_fallback')
        from sentence_transformers import SentenceTransformer
        model_factory = SentenceTransformer
    rss = base.SampledRss()
    rss.start()
    started = time.perf_counter()
    try:
        model = model_factory(m['model_directory'], device=device, local_files_only=True, trust_remote_code=False)
        model.max_seq_length = 512
        # Independent length check immediately before encoding: never silent truncation.
        if any(len(tokenized(model.tokenizer, text, specials=True)['input_ids']) > 512 for text in inputs):
            raise ValueError('encode_tokenizer_limit')
        begin = time.perf_counter()
        matrix = base.checked_vectors(model.encode(inputs, batch_size=4, normalize_embeddings=True,
                                                   convert_to_numpy=True, show_progress_bar=True), len(inputs))
        elapsed = (time.perf_counter() - begin) * 1000
        verify(destination, manifest_sha, tokenizer_factory)
    finally:
        rss.close()
    with (destination / 'window-vectors.npy').open('xb') as f:
        np.save(f, matrix, allow_pickle=False)
    base.write(destination / 'parent-index.json', {'version': 'body-window-parent-index-v1',
                                                  'parents': m['parent_rows']})
    # Byte-identical query cache, not newly encoded or reserialized.
    with (Path(m['old_cache_directory']) / 'query-vectors.npy').open('rb') as src:
        with (destination / 'query-vectors.npy').open('xb') as dst:
            shutil.copyfileobj(src, dst)
    source_query_pin = m['old_query_cache_pins'][str((Path(m['old_cache_directory']) / 'query-vectors.npy').resolve())]
    if base.sha(destination / 'query-vectors.npy') != source_query_pin:
        raise ValueError('copied_query_pin_drift')
    report = {'version': 'body-window-e5-build-v1', 'shadow_only': True, 'promoted': False, 'provider_calls': 0,
              'preencode_manifest_sha256': manifest_sha, 'dimension': 768, 'parent_count': len(m['parent_rows']),
              'window_count': len(inputs), 'query_count': 90, 'new_query_encoding_calls': 0,
              'device': device, 'batch_size': 4, 'fresh_windows_all': True, 'old_passage_vector_reuse': False,
              'source_query_vectors_sha256': source_query_pin, 'query_vectors_byte_identical': True,
              'output_pins': {n: base.sha(destination / n) for n in outputs[:-1]},
              'window_encode_ms': elapsed, 'total_build_ms': (time.perf_counter() - started) * 1000,
              'rss_peak_sampled_bytes': rss.peak, 'rss_scope': 'whole process sampled50ms; not guaranteed instantaneous peak',
              'max_body_tokens': max(r['body_token_count'] for r in m['window_rows']),
              'max_formatted_tokens': max(r['formatted_token_count'] for r in m['window_rows']),
              'end_shrink_window_count': sum(r['end_shrink_token_count'] > 0 for r in m['window_rows']),
              'max_end_shrink_tokens': max(r['end_shrink_token_count'] for r in m['window_rows']),
              'nonwhite_character_coverage': 1.0, 'truncated_inputs': 0,
              'latency_scope': 'offline window encoding, NOT live chatbot latency or deployed CPU/concurrency',
              'semantic_relevance_verified': False, 'legal_validity_verified': False}
    base.write(destination / 'build-manifest.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['prepare', 'encode'])
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--destination', type=Path, default=Path('reports/body-window-channel-v1/cache-v1'))
    parser.add_argument('--old-cache', type=Path)
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--device', choices=['cpu', 'cuda'], default='cuda')
    parser.add_argument('--batch-size', type=int, default=4)
    args = parser.parse_args()
    if args.stage == 'encode' and not args.manifest_sha256:
        parser.error('encode requires independently frozen --manifest-sha256')
    result = (prepare(args.root, args.destination, args.old_cache) if args.stage == 'prepare' else
              encode(args.destination, args.manifest_sha256, args.device, args.batch_size))
    print(json.dumps(result, ensure_ascii=False))
