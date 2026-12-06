"""T3.5 production composition: accepted HO-07, train-only requests and local reports.

No automatic LAUNCH approvals, tokenizer downloads or paid execution. Callables
accept already materialized local evidence and the pinned local student tokenizer.
"""
import copy
import hashlib
import json
import random
from dataclasses import asdict
from pathlib import Path

from tinymath.teacher.preparation import SETTINGS, digest
from tinymath.teacher.standard_transport import candidate_id, require_ready
from tinymath.utils.io import atomic_write_text


def renderer_binding(root):
    root = Path(root)
    return digest({name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                   for name in ('src/tinymath/eval/prompts.py', 'configs/prompts.yaml')})


def build_stage_manifest(train_rows, input_bound, *, root, problems, candidates, seed=0):
    """Seeded prefix of one full train permutation; unchanged D11 requests.

    input_bound(body) supplies an explicit approved liability ceiling. This is
    not a token estimate: production count_policy measures actual provider
    input counts and stops if that approved ceiling is exceeded.
    Only IDs/questions are projected; local gold never reaches the renderer.
    """
    from tinymath.eval.prompts import build_messages
    rows = [{"id": row["id"], "question": row["question"]} for row in train_rows]
    if (type(problems) is not int or not 1 <= problems <= len(rows)
            or type(candidates) is not int or not 1 <= candidates <= 4
            or len({r['id'] for r in rows}) != len(rows)):
        raise ValueError('unique train prefix and bounded candidates required')
    rows.sort(key=lambda row: row['id'])
    random.Random(seed).shuffle(rows)
    selected = rows[:problems]
    requests = []
    for row in selected:
        if not isinstance(row['question'], str) or not row['question'].strip():
            raise ValueError('nonempty train question required')
        body = {**copy.deepcopy(SETTINGS), 'input': build_messages(
            'zero_shot', row['question'], system='default')}
        bound = input_bound(copy.deepcopy(body))
        if type(bound) is not int or bound <= 0:
            raise ValueError('verified positive input token bound required')
        for candidate in range(candidates):
            request = {'problem_id': row['id'], 'candidate': candidate,
                       'input_tokens_bound': bound, 'body': copy.deepcopy(body)}
            request['logical_id'] = candidate_id(request)
            requests.append(request)
    return {'split': 'gsm8k_train', 'renderer_sha256': renderer_binding(root),
            'requests': requests}



def build_pilot_manifest(train_rows, input_bound, *, root, seed=0):
    return build_stage_manifest(train_rows, input_bound, root=root,
                                problems=250, candidates=4, seed=seed)


def build_full_manifest(train_rows, input_bound, *, root, problems, candidates=2, seed=0):
    if type(problems) is not int or not 2000 <= problems <= 6973 or candidates not in {2, 3}:
        raise ValueError('Gate C/D18 full N/k required: N=2000..6973, k=2 or approved 3')
    return build_stage_manifest(train_rows, input_bound, root=root,
                                problems=problems, candidates=candidates, seed=seed)


def preflight_manifest(pilot_manifest):
    """One exact pilot candidate, for at most one count and one generation."""
    return {**copy.deepcopy(pilot_manifest),
            'requests': copy.deepcopy(pilot_manifest['requests'][:1])}


def materialize_pilot(root, input_bound, *, seed=0):
    """Production data access begins only after official T3.5 readiness.

    Official readiness verifies the usable accepted HO-07 and locked train input.
    This local manifest operation never dispatches a provider request itself.
    """
    require_ready(root, 'pilot')
    from tinymath.data.loaders import load_split
    return build_pilot_manifest(load_split('gsm8k_train'), input_bound,
                                root=root, seed=seed)


def export_pilot(root, manifest, state, tokenizer, output_dir, *, envelope, authorization):
    """Score saved successful outputs locally, retain provider usage separately.

    Student completion counts use accepted HO-07 render with native end-of-turn.
    Output is private pilot candidate material, not an accepted or frozen pool.
    """
    require_ready(root, 'pilot')
    import time

    from tinymath.teacher.standard_transport import _validate
    _validate(root, manifest, envelope, authorization, time.time(), None)
    if state.get('binding_sha256') != digest({'envelope': envelope,
                                              'authorization': authorization}):
        raise PermissionError('ledger and authorized manifest differ')
    from tinymath.data.loaders import load_split
    from tinymath.eval.prompts import render
    from tinymath.eval.scorer import score_item
    if manifest['renderer_sha256'] != renderer_binding(root):
        raise PermissionError('accepted renderer binding drift')
    train = {row['id']: row for row in load_split('gsm8k_train')}
    rows, metrics = [], []
    for request in manifest['requests']:
        record = state['records'].get(request['logical_id'])
        if record is None or record['status'] not in {'completed', 'incomplete'}:
            continue
        problem = train[request['problem_id']]
        text = record['text']
        finish = 'length' if record['status'] == 'incomplete' else 'stop'
        score = score_item(text, problem['gold_answer'], finish)
        prefix = render(tokenizer, request['body']['input'], system='default')
        full = render(tokenizer, request['body']['input'], system='default', completion=text)
        prefix_ids = tokenizer.encode(prefix, add_special_tokens=False)
        full_ids = tokenizer.encode(full, add_special_tokens=False)
        if full_ids[:len(prefix_ids)] != prefix_ids:
            raise ValueError('student tokenizer completion boundary does not align')
        rows.append({'id': request['logical_id'], 'source': 'api_teacher',
            'problem_id': problem['id'], 'problem': problem['question'],
            'solution': text, 'final_answer': score.extracted.answer,
            'gold_answer': problem['gold_answer'], 'verified': score.correct,
            'n_completion_tokens': len(full_ids) - len(prefix_ids),
            'meta': {'candidate': request['candidate'], 'response_id': record['response_id'],
                     'provider_usage': record['usage'], 'status': record['status'],
                     'raw_response_sha256': digest(record['raw_response']),
                     'pilot_candidate_only': True}})
        metrics.append(asdict(score))
    report = {'scope': 'private_pilot_candidates_not_accepted_pool',
        'manifest_sha256': digest(manifest), 'requested': len(manifest['requests']),
        'saved_candidates': len(rows), 'correct': sum(s['correct'] for s in metrics),
        'format_failures': sum(s['format_failure'] for s in metrics),
        'truncated': sum(s['truncated'] for s in metrics),
        'student_completion_tokens': sum(r['n_completion_tokens'] for r in rows),
        'spent_microusd': state['spent_microusd'],
        'reserved_microusd': state['reserved_microusd']}
    by_problem = {}
    for request in manifest['requests']:
        by_problem.setdefault(request['problem_id'], [False] * 4)
    for row in rows:
        by_problem[row['problem_id']][row['meta']['candidate']] = row['verified']
    lengths = sorted(row['n_completion_tokens'] for row in rows)
    report.update(ordered_pass_at_k={str(k): sum(any(v[:k]) for v in by_problem.values())
        / len(by_problem) for k in range(1, 5)},
        student_mean_tokens=sum(lengths) / len(lengths) if lengths else None,
        student_p90_tokens=lengths[max(0, (9 * len(lengths) + 9) // 10 - 1)]
            if lengths else None,
        duplicate_outputs=len(rows) - len({r['solution'] for r in rows}),
        quality_review_pending=True)
    destination = Path(output_dir)
    if not destination.resolve().is_relative_to((Path(root) / 'data/teacher').resolve()):
        raise PermissionError('private data/teacher output required')
    destination.mkdir(parents=True, exist_ok=True)
    shard = destination / 'pilot_candidates.jsonl'
    atomic_write_text(shard, ''.join(json.dumps(r, sort_keys=True) + '\n' for r in rows))
    report['shard_sha256'] = hashlib.sha256(shard.read_bytes()).hexdigest()
    atomic_write_text(destination / 'pilot_report.json', json.dumps(report, sort_keys=True)+'\n')
    return report

def local_key(root):
    """Read credentials only when called by the authorized transport."""
    import os
    value = os.environ.get('OPENAI_API_KEY', '')
    if value.strip():
        return value
    path = Path(root) / '.env'
    if path.is_file():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            name, separator, value = line.partition('=')
            if separator and name.strip() == 'OPENAI_API_KEY':
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
                    value = value[1:-1]
                return value
    raise PermissionError('OPENAI_API_KEY is absent; add it locally to environment or ignored .env')


def main():
    import argparse

    from tinymath.teacher.standard_transport import run_standard
    parser = argparse.ArgumentParser(description='Authorized production standard Responses stage')
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--stage', choices=('pilot', 'full'), required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--envelope', type=Path, required=True)
    parser.add_argument('--authorization', type=Path, required=True)
    parser.add_argument('--prior', type=Path, help='Frozen pilot manifest/envelope/auth/state JSON')
    parser.add_argument('--recovery-authorization', type=Path,
                        help='Rayyan-signed one-slot ambiguous-request recovery plan')
    args = parser.parse_args()
    envelope = json.loads(args.envelope.read_text(encoding='utf-8-sig'))
    if 'count_policy' not in envelope:
        raise PermissionError('production CLI requires approved actual input-count policy')
    if envelope.get('stage') != args.stage:
        raise PermissionError('CLI and authorized stage differ')
    manifest = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
    authorization = json.loads(args.authorization.read_text(encoding='utf-8-sig'))
    prior = json.loads(args.prior.read_text(encoding='utf-8-sig')) if args.prior else None
    recovery = (json.loads(args.recovery_authorization.read_text(encoding='utf-8-sig'))
                if args.recovery_authorization else None)
    state = run_standard(args.root, manifest, envelope, authorization,
                         args.root / envelope['ledger_relative_path'],
                         key_reader=lambda: local_key(args.root), prior=prior,
                         authorization_path=args.authorization,
                         envelope_path=args.envelope, manifest_path=args.manifest,
                         recovery_authorization=recovery)
    print(json.dumps({'saved_records': len(state['records']),
                      'spent_microusd': state['spent_microusd'],
                      'reserved_microusd': state['reserved_microusd'],
                      'unresolved_submissions': len(state.get('unresolved_submissions', {})),
                      'recovery_attempts': len(state.get('recovery_attempts', {}))}))
