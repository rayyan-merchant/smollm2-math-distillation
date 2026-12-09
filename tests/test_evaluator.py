"""Synthetic CPU pipeline acceptance and engine adapter contracts, without weights."""

import contextlib
import json
import shutil
import sys
from dataclasses import replace
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from tinymath.eval import evaluator, generation
from tinymath.utils.config import load_yaml
from tinymath.utils.io import read_jsonl, sha256_file, write_jsonl
from tinymath.utils.manifest import write_manifest
from tinymath.utils.tokens import STUDENT_ID


class Tokenizer:
    pad_token_id = None
    eos_token = '<eos>'
    eos_token_id = 99

    def apply_chat_template(self, messages, *, add_generation_prompt, tokenize):
        assert not tokenize
        assert add_generation_prompt
        return ''.join(f"<{m['role']}>{m['content']}\n" for m in messages) + '<assistant>'

    def decode(self, ids, *, skip_special_tokens):
        assert skip_special_tokens
        return ','.join(str(i) for i in ids if i != 99)


@pytest.fixture
def repository(tmp_path, monkeypatch):
    root = evaluator.ROOT
    (tmp_path / 'configs').mkdir()
    for name in ('revisions.yaml', 'prompts.yaml'):
        shutil.copyfile(root / 'configs' / name, tmp_path / 'configs' / name)
    split = tmp_path / 'data/splits'
    split.mkdir(parents=True)
    rows = [{'id': f'fixture_val_{i}', 'question': f'What is {i}+1?',
             'solution': f'{i}+1={i+1}', 'gold_answer': str(i+1)} for i in range(20)]
    write_jsonl(split / 'gsm8k_val.jsonl', rows)
    write_manifest(split)
    monkeypatch.setenv('TINYMATH_ROOT', str(tmp_path))
    # Avoid touching host RNGs in tests; assert the pipeline requests the shared API.
    monkeypatch.setattr(evaluator, 'set_all_seeds', Mock())
    monkeypatch.setattr(evaluator, 'get_student_tokenizer',
                        Mock(side_effect=AssertionError('must use injected tokenizer')))
    return tmp_path


def config(**changes):
    values = dict(run_id='fixture_eval_lr0_s0', config_id='fixture', model_path=STUDENT_ID,
                  revision='a10cc1512eabd3dde888204e902eca88bddb4951',
                  prompt_id='zero_shot', split='gsm8k_val', n_fewshot=0,
                  engine='hf', batch_size=6, n_items=20)
    values.update(changes)
    return evaluator.EvalConfig(**values)


def correct_generator():
    offset = 0

    def generate(texts, params):
        nonlocal offset
        assert params == {'temperature': 0.0, 'max_new_tokens': 512, 'seed': 0}
        assert all(text.endswith('<assistant>') for text in texts)
        result = [evaluator.GenResult(r'\boxed{' + str(i+1) + '}', 'stop', 8)
                  for i in range(offset, offset + len(texts))]
        offset += len(texts)
        return result
    return generate


def test_twenty_item_cpu_acceptance_and_all_evidence(repository):
    cfg = config()
    pred, summary_path = evaluator.run_eval(cfg, correct_generator(), tokenizer=Tokenizer())
    predictions = list(read_jsonl(pred))
    summary = json.loads(summary_path.read_text())
    assert len(predictions) == summary['n'] == 20
    assert summary['accuracy'] == 1.0
    assert summary['ci95'][0] > .8 and summary['ci95'][1] == 1
    assert summary['format_failure_rate'] == summary['truncation_rate'] == 0
    assert summary['mean_output_tokens'] == summary['median_output_tokens'] == 8
    assert summary['p95_output_tokens'] == 8
    assert all(p['correct'] and len(p['prompt_hash']) == 64 for p in predictions)
    assert all(p['gold'] == str(i+1) for i, p in enumerate(predictions))
    assert summary['data_manifest_hash'] == sha256_file(repository / 'data/splits/MANIFEST.json')
    assert summary['provenance']['generation_mode'] == 'injected'
    assert summary['wall_time_s'] >= 0
    run_log = repository / 'results/runs' / f'{cfg.run_id}.json'
    assert json.loads(run_log.read_text())['source_sample_count'] == 20
    assert (repository / 'results/results.csv').exists()
    manifest = json.loads((summary_path.parent / 'MANIFEST.json').read_text())
    for entry in manifest['files']:
        assert sha256_file(summary_path.parent / entry['path']) == entry['sha256']
    assert not list(summary_path.parent.glob('*.lock'))
    evaluator.set_all_seeds.assert_called_once_with(0)


@pytest.mark.parametrize('split', ['gsm8k_test', 'math500', 'param_test', '../gsm8k_val'])
def test_test_splits_refused_before_any_io(repository, monkeypatch, split):
    loader = Mock(side_effect=AssertionError('must not open data'))
    monkeypatch.setattr(evaluator, 'load_split', loader)
    with pytest.raises(PermissionError):
        evaluator.run_eval(config(split=split), correct_generator(), tokenizer=Tokenizer())
    loader.assert_not_called()
    assert not (repository / 'results').exists()


@pytest.mark.parametrize('change', [
    {'run_id': '../escape'}, {'run_id': ''}, {'config_id': 'bad/id'},
    {'revision': 'main'}, {'engine': 'unknown'}, {'batch_size': 0},
    {'n_items': -1}, {'seed': True}, {'seed': -1}, {'n_fewshot': True},
    {'n_fewshot': 1}, {'n_fewshot': 5, 'prompt_id': 'v1'},
    {'temperature': .2}, {'temperature': True}, {'max_new_tokens': 128},
    {'prompt_id': 'other'}, {'system': 'other'},
])
def test_invalid_configs_rejected(change):
    with pytest.raises((ValueError, PermissionError)):
        config(**change)


def test_summary_distinguishes_wrong_format_and_truncated(repository):
    def generate(texts, params):
        return [evaluator.GenResult('no answer', 'length', 512),
                evaluator.GenResult(r'\boxed{999}', 'stop', 5)]
    pred, summary_path = evaluator.run_eval(config(n_items=2), generate, tokenizer=Tokenizer())
    rows = list(read_jsonl(pred))
    summary = json.loads(summary_path.read_text())
    assert summary['accuracy'] == 0
    assert summary['format_failure_rate'] == summary['truncation_rate'] == .5
    assert rows[0]['extracted_answer'] is None and rows[0]['truncated']
    assert not rows[1]['format_failure'] and not rows[1]['truncated']


@pytest.mark.parametrize('results', [
    [], [evaluator.GenResult('', 'stop', 1)] * 3,
    ['not a record'], [evaluator.GenResult('x', 'other', 1)],
    [evaluator.GenResult('x', 'stop', -1)], [evaluator.GenResult('x', 'stop', True)],
    [evaluator.GenResult('x', 'length', 1)], [evaluator.GenResult('x', 'stop', 513)],
])
def test_bad_generator_contract_never_writes_predictions(repository, results):
    with pytest.raises(ValueError):
        evaluator.run_eval(config(n_items=1), lambda *_: results, tokenizer=Tokenizer())
    assert not list((repository / 'results').rglob('predictions.jsonl'))
    assert not list((repository / 'results').rglob('*.lock'))


def test_completed_run_is_idempotent_and_does_not_generate_again(repository):
    cfg = config()
    first = evaluator.run_eval(cfg, correct_generator(), tokenizer=Tokenizer())
    before = [path.read_bytes() for path in first]
    never = Mock(side_effect=AssertionError('completed run must not generate'))
    assert evaluator.run_eval(cfg, never, tokenizer=Tokenizer()) == first
    assert before == [path.read_bytes() for path in first]
    never.assert_not_called()
    assert len((repository / 'results/results.csv').read_text().splitlines()) == 2


def test_incompatible_reuse_and_modified_predictions_are_refused(repository):
    cfg = config()
    pred, _ = evaluator.run_eval(cfg, correct_generator(), tokenizer=Tokenizer())
    with pytest.raises(ValueError, match='provenance'):
        evaluator.run_eval(replace(cfg, n_items=1), correct_generator(), tokenizer=Tokenizer())
    pred.write_text('{}\n')
    with pytest.raises(ValueError, match='modified'):
        evaluator.run_eval(cfg, correct_generator(), tokenizer=Tokenizer())


def test_failed_second_batch_resumes_only_completed_batches(repository):
    cfg = config(batch_size=5)
    first_batch = correct_generator()
    calls = 0

    def interrupted(texts, params):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError('synthetic interruption')
        return first_batch(texts, params)
    with pytest.raises(RuntimeError, match='interruption'):
        evaluator.run_eval(cfg, interrupted, tokenizer=Tokenizer())
    checkpoint = json.loads(next((repository / 'results').rglob('checkpoint.json')).read_text())
    assert len(checkpoint['predictions']) == 5
    generated = []

    def resume(texts, params):
        start = 5 + len(generated)
        generated.extend(texts)
        return [evaluator.GenResult(r'\boxed{' + str(i+1) + '}', 'stop', 8)
                for i in range(start, start + len(texts))]
    _, summary = evaluator.run_eval(cfg, resume, tokenizer=Tokenizer())
    assert len(generated) == 15
    assert json.loads(summary.read_text())['accuracy'] == 1


def test_concurrent_or_uncleared_lock_fails_closed(repository):
    directory = repository / 'results/predictions'
    directory.mkdir(parents=True)
    (directory / f'.{config().run_id}.lock').touch()
    with pytest.raises(RuntimeError, match='lock'):
        evaluator.run_eval(config(), correct_generator(), tokenizer=Tokenizer())


def test_split_hash_mismatch_fails_before_generation(repository):
    with (repository / 'data/splits/gsm8k_val.jsonl').open('a') as stream:
        stream.write('\n')
    never = Mock()
    with pytest.raises(ValueError, match='manifest'):
        evaluator.run_eval(config(), never, tokenizer=Tokenizer())
    never.assert_not_called()


def test_five_shot_uses_locked_order_and_producer_conversion(repository, monkeypatch):
    train = [{'id': f'train_{i}', 'question': f'Example {i}?',
              'solution': f'{i}+1={i+1}', 'gold_answer': str(i+1)} for i in range(5)]
    directory = repository / 'data/splits'
    write_jsonl(directory / 'gsm8k_train.jsonl', train)
    ids = [f'train_{i}' for i in (4, 2, 0, 3, 1)]
    (directory / 'fewshot_ids.json').write_text(json.dumps(ids))
    write_manifest(directory)
    producer = ModuleType('tinymath.data.gsm8k_convert')
    producer.convert_solution = Mock(side_effect=lambda source: 'CONVERTED ' + source)
    monkeypatch.setitem(sys.modules, producer.__name__, producer)
    examples = evaluator._fewshot(repository)
    assert [e['id'] for e in examples] == ids
    assert all('CONVERTED' in e['solution'] for e in examples)
    assert all('#### ' in call.args[0] for call in producer.convert_solution.call_args_list)
    seen = []

    def generate(texts, params):
        seen.extend(texts)
        return [evaluator.GenResult(r'\boxed{1}', 'stop', 4)]
    evaluator.run_eval(config(n_items=1, n_fewshot=5), generate, tokenizer=Tokenizer())
    assert seen[0].count('<assistant>') == 6
    positions = [seen[0].index('Example ' + i.rsplit('_', 1)[1]) for i in ids]
    assert positions == sorted(positions)


def test_five_shot_missing_producer_is_an_explicit_block(repository, monkeypatch):
    monkeypatch.setitem(sys.modules, 'tinymath.data.gsm8k_convert', None)
    with pytest.raises(RuntimeError, match='T3.1'):
        evaluator._fewshot(repository)


def test_hf_results_exclude_padded_prompt_and_padding_after_eos():
    sequences = np.array([[0, 1, 2, 10, 99, 99], [0, 4, 5, 20, 21, 22]])
    results = generation._hf_results(sequences, 3, [99], Tokenizer(), 3)
    assert results == [evaluator.GenResult('10', 'stop', 2),
                       evaluator.GenResult('20,21,22', 'length', 3)]
    with pytest.raises(ValueError):
        generation._hf_results(np.array([[1, 2]]), 1, [99], Tokenizer(), 3)


def test_vllm_adapter_pins_both_revisions_and_eos_only(monkeypatch):
    module = ModuleType('vllm')
    llm = Mock()
    llm.generate.return_value = [SimpleNamespace(outputs=[SimpleNamespace(
        text='answer', finish_reason='stop', token_ids=[1, 2, 99],
    )])]
    module.LLM = Mock(return_value=llm)
    module.SamplingParams = Mock(side_effect=lambda **kwargs: kwargs)
    monkeypatch.setitem(sys.modules, 'vllm', module)
    generate = generation.make_generator(config(engine='vllm'), Tokenizer(),
                                          tokenizer_revision=config().revision)
    assert generate(['prompt'], {'seed': 0, 'max_new_tokens': 512}) == [
        evaluator.GenResult('answer', 'stop', 3),
    ]
    assert module.LLM.call_args.kwargs['revision'] == config().revision
    assert module.LLM.call_args.kwargs['tokenizer_revision'] == config().revision
    assert module.LLM.call_args.kwargs['generation_config'] == 'vllm'
    assert module.LLM.call_args.kwargs['dtype'] == 'float16'
    params = module.SamplingParams.call_args.kwargs
    assert params['temperature'] == 0 and params['max_tokens'] == 512
    assert params['stop'] is None and params['stop_token_ids'] is None
    assert params['ignore_eos'] is False
    assert llm.generate.call_args.kwargs['tokenization_kwargs'] == {'add_special_tokens': False}


def test_hf_adapter_uses_left_padding_greedy_and_fresh_generation_settings(monkeypatch):
    torch = ModuleType('torch')
    torch.cuda = SimpleNamespace(is_available=lambda: True)
    torch.float16 = 'float16'
    torch.inference_mode = contextlib.nullcontext
    transformers = ModuleType('transformers')
    model = Mock(device='cuda:0', generation_config=SimpleNamespace(eos_token_id=[99]))
    model.generate.return_value = np.array([[1, 2, 10, 99]])
    transformers.AutoModelForCausalLM = SimpleNamespace(from_pretrained=Mock(return_value=model))
    transformers.GenerationConfig = Mock(side_effect=lambda **kwargs: kwargs)
    monkeypatch.setitem(sys.modules, 'torch', torch)
    monkeypatch.setitem(sys.modules, 'transformers', transformers)

    class Batch(dict):
        def to(self, device):
            assert device == 'cuda:0'
            return self

    class BatchTokenizer(Tokenizer):
        def __call__(self, texts, **kwargs):
            assert kwargs == dict(padding=True, truncation=False,
                                  add_special_tokens=False, return_tensors='pt')
            return Batch(input_ids=np.array([[1, 2]]), attention_mask=np.array([[1, 1]]))
    tokenizer = BatchTokenizer()
    generate = generation.make_generator(config(), tokenizer, tokenizer_revision=config().revision)
    assert generate(['prompt'], {'max_new_tokens': 512}) == [
        evaluator.GenResult('10', 'stop', 2),
    ]
    assert tokenizer.padding_side == 'left' and tokenizer.pad_token == tokenizer.eos_token
    assert transformers.GenerationConfig.call_args.kwargs == dict(
        do_sample=False, num_beams=1, num_return_sequences=1,
        max_new_tokens=512, eos_token_id=[99], pad_token_id=None,
    )


def test_example_configs_use_distinct_run_ids_and_identical_twenty_items():
    configs = [evaluator.EvalConfig(**load_yaml(evaluator.ROOT / 'configs/eval' / name))
               for name in ('base_val20_hf.yaml', 'base_val20_vllm.yaml')]
    assert configs[0].run_id != configs[1].run_id
    assert configs[0].n_items == configs[1].n_items == 20
    assert configs[0].split == configs[1].split == 'gsm8k_val'


def test_current_item_answer_never_enters_generation_prompt(repository):
    path = repository / 'data/splits/gsm8k_val.jsonl'
    rows = list(read_jsonl(path))
    rows[0]['gold_answer'] = '987654321'
    write_jsonl(path, rows)
    write_manifest(path.parent)
    seen = []

    def generate(texts, params):
        seen.extend(texts)
        return [evaluator.GenResult(r'\boxed{1}', 'stop', 4)]
    evaluator.run_eval(config(n_items=1), generate, tokenizer=Tokenizer())
    assert '987654321' not in seen[0]


def test_base_and_tokenizer_pin_mismatch_fail_before_generation(repository):
    never = Mock()
    with pytest.raises(ValueError, match='revision'):
        evaluator.run_eval(config(revision='f'*40), never, tokenizer=Tokenizer())
    path = repository / 'configs/prompts.yaml'
    settings = load_yaml(path)
    settings['model_revision'] = 'f'*40
    import yaml
    path.write_text(yaml.safe_dump(settings))
    with pytest.raises(ValueError, match='tokenizer pin'):
        evaluator.run_eval(config(), never, tokenizer=Tokenizer())
    never.assert_not_called()


def test_real_engine_contract_records_single_gpu_wall_hours(repository, monkeypatch):
    torch = ModuleType('torch')
    torch.cuda = SimpleNamespace(is_available=lambda: True,
                                 get_device_name=lambda index: 'fixture GPU')
    monkeypatch.setitem(sys.modules, 'torch', torch)
    monkeypatch.setattr(generation, 'make_generator', Mock(return_value=correct_generator()))
    _, summary = evaluator.run_eval(config(), tokenizer=Tokenizer())
    record = json.loads(summary.read_text())['run_log']
    assert record['gpu_type'] == 'fixture GPU'
    assert record['gpu_hours'] == record['wall_time_s'] / 3600


def test_real_engine_no_gpu_fails_before_loading_weights(repository, monkeypatch):
    torch = ModuleType('torch')
    torch.cuda = SimpleNamespace(is_available=lambda: False)
    monkeypatch.setitem(sys.modules, 'torch', torch)
    never = Mock(side_effect=AssertionError('no model construction'))
    monkeypatch.setattr(generation, 'make_generator', never)
    with pytest.raises(RuntimeError, match='CUDA GPU'):
        evaluator.run_eval(config(), tokenizer=Tokenizer())
    never.assert_not_called()


def _format_audit_fixture(tmp_path, *, missing=True, bad_metric=False, bad_prompt=False):
    import hashlib
    import zipfile

    from tinymath.eval.audit_validation import audit_bundle
    from tinymath.eval.scorer import score_item

    rows = [{'id': f'fixture_{i}', 'question': f'Fixture question {i}?',
             'gold_answer': '5'} for i in range(20)]
    prompts = {r['id']: 'fixture_prompt_hash' for r in rows}
    members = {}
    for engine in ('hf', 'vllm'):
        predictions = []
        for row in rows:
            text = 'Final numerical answer: 5' if missing else r'\boxed{5}'
            scored = score_item(text, '5', 'stop')
            predictions.append({
                'id': row['id'], 'gold': '5', 'prompt_hash': 'wrong' if bad_prompt
                else prompts[row['id']], 'raw_output': text, 'finish_reason': 'stop',
                'correct': scored.correct, 'format_failure': scored.format_failure,
                'truncated': scored.truncated, 'extracted_answer': scored.extracted.answer,
                'n_output_tokens': 8,
            })
        prediction_bytes = ('\n'.join(json.dumps(r) for r in predictions)+'\n').encode()
        digest = hashlib.sha256(prediction_bytes).hexdigest()
        summary = {
            'n': 20, 'accuracy': .5 if bad_metric else float(not missing),
            'format_failure_rate': float(missing), 'truncation_rate': 0,
            'mean_output_tokens': 8, 'median_output_tokens': 8, 'p95_output_tokens': 8,
            'predictions_sha256': digest,
            'provenance': {'generation_mode': engine, 'git_commit': 'f'*40,
                           'config': {'split': 'gsm8k_val', 'prompt_id': 'zero_shot',
                                      'system': 'default', 'n_fewshot': 0,
                                      'temperature': 0, 'max_new_tokens': 512, 'n_items': 20}},
        }
        summary_bytes = json.dumps(summary).encode()
        members[f'{engine}/predictions.jsonl'] = prediction_bytes
        members[f'{engine}/summary.json'] = summary_bytes
        manifest = {'files': [
            {'path': 'predictions.jsonl', 'sha256': digest},
            {'path': 'summary.json', 'sha256': hashlib.sha256(summary_bytes).hexdigest()},
            {'path': 'checkpoint.json', 'sha256': 'deliberately not transferred'},
        ]}
        members[f'{engine}/MANIFEST.json'] = json.dumps(manifest).encode()
    transfer = {'evaluated_commit': 'f'*40, 'files': [
        {'path': path, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        for path, data in members.items()
    ]}
    members['TRANSFER.json'] = json.dumps(transfer).encode()
    archive = tmp_path / 'fixture.zip'
    with zipfile.ZipFile(archive, 'w') as package:
        for name, data in members.items():
            package.writestr(name, data)
    archive_digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    return archive, archive_digest, rows, prompts, audit_bundle


def test_format_audit_does_not_turn_two_missing_answers_into_engine_agreement(tmp_path):
    archive, digest, rows, prompts, audit = _format_audit_fixture(tmp_path)
    report = audit(archive, digest, validation_rows=rows, prompt_hashes=prompts)
    assert report['engines']['hf']['accuracy'] == 0
    assert report['engines']['hf']['format_failure_rate'] == 1
    assert report['engines']['hf']['outputs_with_final_numerical_label'] == 20
    assert report['cross_engine_diagnostics']['items_with_two_present_extractions'] == 0
    assert report['cross_engine_diagnostics']['agreement_on_present_extractions'] is None
    assert report['cross_engine_diagnostics']['is_T2_6_acceptance'] is False


def test_format_audit_accepts_valid_boxed_answers_with_unchanged_policy(tmp_path):
    archive, digest, rows, prompts, audit = _format_audit_fixture(tmp_path, missing=False)
    report = audit(archive, digest, validation_rows=rows, prompt_hashes=prompts)
    assert report['engines']['hf']['accuracy'] == 1
    assert report['cross_engine_diagnostics']['items_with_two_present_extractions'] == 20
    assert report['cross_engine_diagnostics']['agreement_on_present_extractions'] == 1


@pytest.mark.parametrize('options,expected', [
    ({'bad_metric': True}, 'metric'), ({'bad_prompt': True}, 'prompt hash'),
])
def test_format_audit_refuses_metrics_or_prompt_inconsistencies(tmp_path, options, expected):
    archive, digest, rows, prompts, audit = _format_audit_fixture(tmp_path, **options)
    with pytest.raises(ValueError, match=expected):
        audit(archive, digest, validation_rows=rows, prompt_hashes=prompts)


def test_format_audit_requires_the_expected_archive_digest(tmp_path):
    archive, _, rows, prompts, audit = _format_audit_fixture(tmp_path)
    with pytest.raises(ValueError, match='archive SHA256'):
        audit(archive, 'wrong', validation_rows=rows, prompt_hashes=prompts)


@pytest.mark.parametrize('text,format_failure', [
    ('Final numerical answer: 5', True),
    ('Final numerical answer: The synthetic total is 5.', True),
    ('Answer: 5', True), ('The final answer is 5.', False), (r'\boxed{5}', False),
])
def test_format_diagnosis_preserves_predeclared_extraction_contract(text, format_failure):
    from tinymath.eval.scorer import score_item

    assert score_item(text, '5', 'stop').format_failure is format_failure


@pytest.mark.parametrize('variant,prompt,nshot', [('v1', 'v1', 0),
                                                ('five_shot', 'zero_shot', 5)])
def test_format_probe_configs_use_only_predeclared_variants(variant, prompt, nshot):
    cfg = evaluator.EvalConfig(**load_yaml(
        evaluator.ROOT / f'configs/eval/format_probe_{variant}_hf.yaml',
    ))
    assert cfg.prompt_id == prompt and cfg.n_fewshot == nshot
    assert cfg.system == 'default' and cfg.split == 'gsm8k_val'
    assert cfg.max_new_tokens == 512 and cfg.temperature == 0 and cfg.n_items == 20
    assert cfg.run_id.startswith('format_probe_')
    assert cfg.run_id != 'smoke_hf_lr0_s0'


def _kaggle_probe_fixture():
    import hashlib

    from tinymath.eval.kaggle_probe_task import token_digest

    requests = []
    for variant, prompt, nshot in [('v1', 'v1', 0), ('five_shot', 'zero_shot', 5)]:
        cfg = dict(config().__dict__)
        cfg.update(run_id=f'format_probe_{variant}_hf_lr0_s0', prompt_id=prompt, n_fewshot=nshot)
        items = [{'id': f'fixture_{i}', 'prompt': f'Synthetic prompt {i}',
                  'prompt_sha256': hashlib.sha256(f'Synthetic prompt {i}'.encode()).hexdigest(),
                  'token_ids_sha256': token_digest([i])} for i in range(20)]
        requests.append({'variant': variant, 'config': cfg, 'items': items})
    return {'requests': requests}


def test_kaggle_generation_payload_accepts_only_approved_prompts_and_no_gold():
    from tinymath.eval.kaggle_probe_task import validate_payload

    payload = _kaggle_probe_fixture()
    validate_payload(payload)
    payload['requests'][0]['items'][0]['gold_answer'] = 'must never leave scoring side'
    with pytest.raises(ValueError, match='only rendered prompts'):
        validate_payload(payload)


@pytest.mark.parametrize('change', ['temperature', 'count', 'prompt_bytes'])
def test_kaggle_generation_payload_refuses_drift(change):
    from tinymath.eval.kaggle_probe_task import validate_payload

    payload = _kaggle_probe_fixture()
    if change == 'temperature':
        payload['requests'][0]['config']['temperature'] = .5
    elif change == 'count':
        payload['requests'][0]['items'].pop()
    else:
        payload['requests'][0]['items'][0]['prompt'] = 'Changed bytes'
    with pytest.raises(ValueError):
        validate_payload(payload)


def test_kaggle_bootstrap_preserves_locked_environment(tmp_path, monkeypatch):
    from tinymath.eval.kaggle_probe_worker import use_bootstrap_tools

    monkeypatch.setenv('PATH', '/original/bin')
    monkeypatch.setenv('PYTHONPATH', '/bootstrap/packages')
    use_bootstrap_tools(tmp_path)
    import os
    assert os.environ['PATH'] == f'{tmp_path}/bin:/original/bin'
    assert 'PYTHONPATH' not in os.environ


def test_kaggle_sealed_package_refuses_hash_drift_and_path_escape(tmp_path):
    import hashlib
    import io
    import zipfile

    from tinymath.eval.kaggle_probe_worker import unpack

    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w') as archive:
        archive.writestr('../escape', 'must not write')
    payload = stream.getvalue()
    with pytest.raises(ValueError, match='hash'):
        unpack(payload, 'wrong', tmp_path/'output')
    with pytest.raises(ValueError, match='unsafe'):
        unpack(payload, hashlib.sha256(payload).hexdigest(), tmp_path/'output')
    assert not (tmp_path/'escape').exists()


def test_kaggle_result_acceptance_requires_exact_terminal_complete(tmp_path):
    from tinymath.eval.kaggle_probe_results import verify_and_score

    for status in ('QUEUED', 'RUNNING', 'INCOMPLETE', 'ERROR'):
        with pytest.raises(ValueError, match='completed'):
            verify_and_score(tmp_path, tmp_path, [], terminal_status=status)


def test_kaggle_results_score_only_after_receipt_hashes_and_ids_verify(tmp_path):
    import zipfile

    from tinymath.eval.kaggle_probe_results import verify_and_score

    stage, output = tmp_path/'stage', tmp_path/'output'
    stage.mkdir()
    output.mkdir()
    payload = _kaggle_probe_fixture()
    payload.update(source_commit='a'*40, config_source_commit='b'*40)
    (stage/'request.json').write_text(json.dumps(payload))
    with zipfile.ZipFile(stage/'payload.zip', 'w') as archive:
        archive.writestr('repo/envs/train.txt', 'torch==fixture\n')
    submission = dict(worker_sha256='worker', payload_sha256=sha256_file(stage/'payload.zip'),
                      source_commit='a'*40, config_source_commit='b'*40,
                      kernel='fixture/private', submitted_version=1)
    (stage/'submission.json').write_text(json.dumps(submission))
    receipt = dict(status='passed', worker_sha256='worker',
                   payload_sha256=submission['payload_sha256'], elapsed_seconds=1)
    (output/'receipt.json').write_text(json.dumps(receipt))
    generation = dict(status='passed', input_sha256=sha256_file(stage/'request.json'),
                      source_commit='a'*40, config_source_commit='b'*40, gpu_type='fixture T4',
                      library_versions={'torch':'fixture'}, probes={})
    for request in payload['requests']:
        variant = request['variant']
        file = output/variant/'predictions.jsonl'
        rows = [dict(id=item['id'], prompt_hash=item['prompt_sha256'], raw_output=r'\boxed{5}',
                     finish_reason='stop', n_output_tokens=5, latency_s=.1)
                for item in request['items']]
        write_jsonl(file, rows)
        generation['probes'][variant] = dict(
            predictions_sha256=sha256_file(file), n=20, truncated=0, generation_seconds=1,
            run_id=request['config']['run_id'], config=request['config'])
    (output/'generation.json').write_text(json.dumps(generation))
    local = [dict(id=f'fixture_{i}', gold_answer='5') for i in range(20)]
    report, predictions = verify_and_score(output, stage, local, terminal_status='COMPLETE')
    assert report['probes']['v1']['correct'] == 20
    assert report['validation_gold_uploaded'] is False
    assert predictions['v1'][0]['gold'] == '5'
    raw = output/'v1/predictions.jsonl'
    raw.write_text(raw.read_text()+'\n')
    with pytest.raises(ValueError, match='prediction bytes'):
        verify_and_score(output, stage, local, terminal_status='COMPLETE')


# T5.2 tests below create separate synthetic Git roots. They never invoke the
# final evaluator against this project's real data or its real Git tags.
def _final_git(root, *args):
    import subprocess
    return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()


@pytest.fixture
def final_repository(tmp_path, monkeypatch):
    import hashlib

    from tinymath.eval import final_eval

    for relative in final_eval.CRITICAL_SOURCES:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((final_eval.ROOT / relative).read_bytes())
    (tmp_path / 'configs').mkdir()
    for name in ('prompts.yaml', 'revisions.yaml'):
        shutil.copyfile(final_eval.ROOT / 'configs' / name, tmp_path / 'configs' / name)
    checkpoint = tmp_path / 'checkpoints/fixture/seed0'
    checkpoint.mkdir(parents=True)
    (checkpoint / 'weights.bin').write_bytes(b'SYNTHETIC FIXTURE, NOT MODEL WEIGHTS')
    datasets = {}
    for name, (relative, _) in final_eval.DATASETS.items():
        path = tmp_path / relative
        rows = [{'id': f'fixture_{name}_{i}', 'question': f'Synthetic {name} question {i}?',
                 'gold_answer': '5', 'solution': 'Synthetic reasoning.'} for i in range(2)]
        write_jsonl(path, rows)
        datasets[name] = {'path': relative, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                          'rows': len(rows)}
    _final_git(tmp_path, 'init', '-q')
    _final_git(tmp_path, 'config', 'user.name', 'Synthetic fixture')
    _final_git(tmp_path, 'config', 'user.email', 'fixture@example.invalid')
    _final_git(tmp_path, 'add', 'src', 'configs')
    _final_git(tmp_path, 'commit', '-qm', 'Synthetic source fixture')
    source_commit = _final_git(tmp_path, 'rev-parse', 'HEAD')
    cfg = {
        'config_id': 'fixture', 'kind': 'model_only', 'revision': config().revision,
        'prompt_id': 'zero_shot', 'system': 'default', 'n_fewshot': 0,
        'scorer_commit': source_commit, 'prompt_config_sha256': sha256_file(
            tmp_path/'configs/prompts.yaml'), 'seeds': [0, 1],
        'checkpoints': {str(seed): {'path': 'checkpoints/fixture/seed0',
                                  'sha256': final_eval.checkpoint_digest(checkpoint)}
                        for seed in (0, 1)},
        'decoding': {'engine': 'hf', 'batch_size': 2, 'max_new_tokens': 512,
                     'temperature': 0.0, 'stop': 'eos'},
    }
    plan = {'schema_version': 1, 'tokenizer_revision': config().revision,
            'datasets': datasets, 'configs': [cfg]}
    _final_refreeze(tmp_path, plan)
    monkeypatch.setenv('TINYMATH_ROOT', str(tmp_path))
    monkeypatch.setenv('TINYMATH_FINAL', '1')
    monkeypatch.setattr(final_eval, 'set_all_seeds', Mock())
    reader = Mock(wraps=final_eval.load_split)
    monkeypatch.setattr(final_eval, 'load_split', reader)
    return tmp_path, plan, reader


def _final_refreeze(root, plan):
    (root/'frozen_configs.json').write_text(json.dumps(plan, sort_keys=True, indent=2)+'\n')
    _final_git(root, 'add', 'frozen_configs.json')
    _final_git(root, 'commit', '--allow-empty', '-qm', 'Synthetic frozen plan')
    _final_git(root, 'tag', '-f', 'freeze')


def _final_generator(prompts, params):
    from tinymath.eval.evaluator import GenResult
    assert params['max_new_tokens'] == 512
    assert params['stop'] == 'eos'
    assert params['frozen_config']['config_id'] == 'fixture'
    assert all('gold_answer' not in text for text in prompts)
    return [GenResult(r'\boxed{5}', 'stop', 5) for _ in prompts]


def test_final_first_fixture_run_succeeds_second_is_permanently_refused(final_repository):
    from tinymath.eval import final_eval
    root, _, reader = final_repository
    directory, summary_path = final_eval.run_final(
        'fixture', 0, root=root, tokenizer=Tokenizer(), generate_fn=_final_generator,
    )
    summary = json.loads(summary_path.read_text())
    assert summary['phase'] == 'final'
    assert set(summary['datasets']) == {'gsm8k_test', 'math500', 'param_test'}
    assert all(s['n'] == 2 and s['accuracy'] == 1 for s in summary['datasets'].values())
    assert reader.call_count == 3
    assert all(call.kwargs == {'final': True} for call in reader.call_args_list)
    assert (directory/'MANIFEST.json').exists()
    journal = root/'results/final/model_only/.locks/fixture.lock.json'
    assert json.loads(journal.read_text())['attempts']['0']['status'] == 'complete'
    reader.reset_mock()
    with pytest.raises(final_eval.FinalEvalIncident, match='DECISIONS.md'):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                             generate_fn=_final_generator)
    reader.assert_not_called()


def test_final_predictions_preserve_error_review_context(final_repository):
    from tinymath.eval import final_eval
    from tinymath.utils.io import read_jsonl, sha256_file, write_jsonl

    root, plan, _ = final_repository
    path = root / 'data/param/param_test.jsonl'
    rows = list(read_jsonl(path))
    for row in rows:
        row['template_id'] = 'synthetic_review_template'
    write_jsonl(path, rows)
    plan['datasets']['param_test']['sha256'] = sha256_file(path)
    _final_refreeze(root, plan)
    output, _ = final_eval.run_final(
        'fixture', 0, root=root, tokenizer=Tokenizer(), generate_fn=_final_generator,
    )
    saved = list(read_jsonl(output / 'param_test.jsonl'))
    assert [r['question'] for r in saved] == [r['question'] for r in rows]
    assert all(r['template_id'] == 'synthetic_review_template' for r in saved)
    assert all(r['correct'] is True for r in saved)


def test_final_each_frozen_seed_can_run_once(final_repository):
    from tinymath.eval import final_eval
    root, _, _ = final_repository
    for seed in (0, 1):
        final_eval.run_final('fixture', seed, root=root, tokenizer=Tokenizer(),
                             generate_fn=_final_generator)
    journal = json.loads((root/'results/final/model_only/.locks/fixture.lock.json').read_text())
    assert set(journal['attempts']) == {'0', '1'}
    assert len(list((root/'results/runs').glob('*.json'))) == 2


@pytest.mark.parametrize('failure', ['missing_tag', 'missing_plan', 'edited_plan',
                                     'checkpoint', 'prompt', 'source', 'dataset',
                                     'unlisted_config', 'unlisted_seed', 'missing_optin'])
def test_final_guards_refuse_before_gold_io(final_repository, monkeypatch, failure):
    from tinymath.eval import final_eval
    root, _, reader = final_repository
    identifier, seed = 'fixture', 0
    if failure == 'missing_tag':
        _final_git(root, 'tag', '-d', 'freeze')
    elif failure == 'missing_plan':
        (root/'frozen_configs.json').unlink()
    elif failure == 'edited_plan':
        with (root/'frozen_configs.json').open('a') as stream:
            stream.write(' ')
    elif failure == 'checkpoint':
        (root/'checkpoints/fixture/seed0/weights.bin').write_bytes(b'modified synthetic bytes')
    elif failure == 'prompt':
        with (root/'configs/prompts.yaml').open('a') as stream:
            stream.write('\n')
    elif failure == 'source':
        with (root/'src/tinymath/eval/scorer.py').open('a') as stream:
            stream.write('\n')
    elif failure == 'dataset':
        with (root/'data/raw/math500.jsonl').open('a') as stream:
            stream.write('\n')
    elif failure == 'unlisted_config':
        identifier = 'not_frozen'
    elif failure == 'unlisted_seed':
        seed = 2
    elif failure == 'missing_optin':
        monkeypatch.delenv('TINYMATH_FINAL')
    with pytest.raises(final_eval.FinalEvalRefused):
        final_eval.run_final(identifier, seed, root=root, tokenizer=Tokenizer(),
                             generate_fn=_final_generator)
    reader.assert_not_called()
    assert not list((root/'results').rglob('*.jsonl'))


def test_final_failed_attempt_remains_consumed_and_blocks_other_seeds(final_repository):
    from tinymath.eval import final_eval
    root, _, reader = final_repository
    calls = 0

    def interrupted(prompts, params):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError('synthetic interrupted generation')
        return _final_generator(prompts, params)
    with pytest.raises(RuntimeError, match='synthetic interrupted'):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                             generate_fn=interrupted)
    journal = json.loads((root/'results/final/model_only/.locks/fixture.lock.json').read_text())
    assert journal['attempts']['0']['status'] == 'failed'
    reader.reset_mock()
    for seed in (0, 1):
        with pytest.raises(final_eval.FinalEvalIncident, match='DECISIONS.md'):
            final_eval.run_final('fixture', seed, root=root, tokenizer=Tokenizer(),
                                 generate_fn=_final_generator)
    reader.assert_not_called()


def test_final_existing_or_concurrent_evidence_cannot_be_overwritten(final_repository):
    from tinymath.eval import final_eval
    root, _, reader = final_repository
    output = root/'results/final/model_only/fixture/seed_0'
    output.mkdir(parents=True)
    evidence = output/'prior.txt'
    evidence.write_text('Preserve synthetic prior evidence')
    with pytest.raises(final_eval.FinalEvalIncident):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                             generate_fn=_final_generator)
    assert evidence.read_text() == 'Preserve synthetic prior evidence'
    reader.assert_not_called()
    guard = root/'results/final/model_only/.locks/fixture.guard'
    guard.touch()
    with pytest.raises(final_eval.FinalEvalIncident, match='Concurrent'):
        final_eval.run_final('fixture', 1, root=root, tokenizer=Tokenizer(),
                             generate_fn=_final_generator)
    assert guard.exists()
    reader.assert_not_called()


def test_final_input_change_during_generation_fails_and_retains_attempt(final_repository):
    from tinymath.eval import final_eval
    root, _, _ = final_repository

    def modifies_checkpoint(prompts, params):
        (root/'checkpoints/fixture/seed0/weights.bin').write_bytes(b'changed during synthetic run')
        return _final_generator(prompts, params)
    with pytest.raises(final_eval.FinalEvalRefused, match='checkpoint hash'):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                             generate_fn=modifies_checkpoint)
    journal = json.loads((root/'results/final/model_only/.locks/fixture.lock.json').read_text())
    assert journal['attempts']['0']['status'] == 'failed'


def test_final_symlinked_checkpoint_is_refused(final_repository):
    from tinymath.eval import final_eval
    root, _, reader = final_repository
    original = root/'checkpoints/fixture/seed0/weights.bin'
    original.rename(original.with_name('original.bin'))
    original.symlink_to(original.with_name('original.bin'))
    with pytest.raises(final_eval.FinalEvalRefused, match='symlink'):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                             generate_fn=_final_generator)
    reader.assert_not_called()


def test_final_fixture_root_cannot_load_real_model(final_repository):
    from tinymath.eval import final_eval
    root, _, reader = final_repository
    with pytest.raises(final_eval.FinalEvalRefused, match='injected'):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer())
    reader.assert_not_called()


def test_final_math500_uses_symbolic_scoring(final_repository):
    from tinymath.eval import final_eval
    root, plan, _ = final_repository
    path = root/'data/raw/math500.jsonl'
    records = [{'id': f'fixture_math_{i}', 'question': 'Synthetic MATH_SYMBOLIC: simplify 1+x.',
                'gold_answer': '1+x'} for i in range(2)]
    write_jsonl(path, records)
    plan['datasets']['math500']['sha256'] = sha256_file(path)
    _final_refreeze(root, plan)

    def generate(prompts, params):
        return [evaluator.GenResult(r'\boxed{x+1}' if 'MATH_SYMBOLIC' in p else r'\boxed{5}',
                                    'stop', 5) for p in prompts]
    _, summary = final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                                      generate_fn=generate)
    assert json.loads(summary.read_text())['datasets']['math500']['accuracy'] == 1


def test_final_custom_driver_receives_frozen_system_settings(final_repository):
    from tinymath.eval import final_eval
    root, plan, _ = final_repository
    cfg = plan['configs'][0]
    cfg.update(kind='system', verifier={'checks': ['C1'], 'max_candidates': 5})
    cfg['decoding']['temperature'] = .7
    _final_refreeze(root, plan)
    seen = []

    def generate(prompts, params):
        seen.append(params['frozen_config']['verifier']['checks'][:])
        params['frozen_config']['verifier']['checks'].append('MUTATION')
        return _final_generator(prompts, params)
    _, summary_path = final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                                           generate_fn=generate)
    summary = json.loads(summary_path.read_text())
    assert all(checks == ['C1'] for checks in seen)
    assert summary['frozen_config']['verifier']['checks'] == ['C1']
    assert summary['generation_mode'] == 'fixture_injected'
    assert 'system' in str(summary_path)


@pytest.mark.parametrize('kind,status', [('model_only', 0), ('system', 0),
                                        ('model_only', 10), ('model_only', 20)])
def test_final_real_gate_dispatch_does_not_treat_done_as_permission(monkeypatch, kind, status):
    from tinymath.eval import final_eval
    torch = ModuleType('torch')
    torch.cuda = SimpleNamespace(is_available=lambda: True,
                                 get_device_name=lambda _: 'synthetic GPU metadata')
    monkeypatch.setitem(sys.modules, 'torch', torch)
    check = Mock(return_value=SimpleNamespace(returncode=status))
    monkeypatch.setattr(final_eval.subprocess, 'run', check)
    if status:
        with pytest.raises(final_eval.FinalEvalRefused, match='readiness'):
            final_eval._human_ready({'kind': kind})
    else:
        assert final_eval._human_ready({'kind': kind}) == 'synthetic GPU metadata'
    assert check.call_args.args[0][-1] == ('T5.5' if kind == 'model_only' else 'T5.6')


def test_final_loader_root_mismatch_refuses_without_io(final_repository, monkeypatch):
    from tinymath.eval import final_eval
    root, _, reader = final_repository
    monkeypatch.delenv('TINYMATH_ROOT')
    with pytest.raises(final_eval.FinalEvalRefused, match='loader root'):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                             generate_fn=_final_generator)
    reader.assert_not_called()


@pytest.fixture
def five_shot_final_repository(final_repository):
    from tinymath.eval import final_eval
    root, plan, reader = final_repository
    training = root / 'data/splits/gsm8k_train.jsonl'
    rows = [{'id': f'exemplar_{i}', 'question': f'Synthetic example {i}: 2+3?',
             'solution': '2+3=5', 'gold_answer': '5'} for i in range(6)]
    write_jsonl(training, rows)
    (root / 'data/splits/fewshot_ids.json').write_text(json.dumps([r['id'] for r in rows[:5]]))
    plan['configs'][0]['n_fewshot'] = 5
    plan['fewshot_inputs'] = {
        name: {'path': relative, 'sha256': sha256_file(root / relative)}
        for name, relative in final_eval.FEWSHOT_INPUTS.items()
    }
    _final_refreeze(root, plan)
    return root, plan, reader


@pytest.mark.parametrize('changed', ['ids', 'training', 'converter', 'missing_pins', 'symlink'])
def test_final_five_shot_changes_refused_before_gold_or_generation(
    five_shot_final_repository, changed,
):
    from tinymath.eval import final_eval
    root, plan, reader = five_shot_final_repository
    if changed == 'ids':
        # Still five valid train IDs: replacement used to pass every guard.
        (root / final_eval.FEWSHOT_INPUTS['ids']).write_text(
            json.dumps([f'exemplar_{i}' for i in range(1, 6)]))
    elif changed == 'training':
        path = root / final_eval.FEWSHOT_INPUTS['training']
        rows = list(read_jsonl(path))
        rows[0]['question'] = 'Replaced synthetic exemplar?'
        write_jsonl(path, rows)
    elif changed == 'converter':
        with (root / final_eval.FEWSHOT_INPUTS['converter']).open('a') as stream:
            stream.write('\n# changed converter\n')
    elif changed == 'missing_pins':
        del plan['fewshot_inputs']
        _final_refreeze(root, plan)
    else:
        path = root / final_eval.FEWSHOT_INPUTS['ids']
        original = path.with_suffix('.original')
        path.rename(original)
        path.symlink_to(original)
    generate = Mock(side_effect=AssertionError('generation must not begin'))
    with pytest.raises(final_eval.FinalEvalRefused):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(), generate_fn=generate)
    reader.assert_not_called()
    generate.assert_not_called()
    assert not (root / 'results/final/model_only/.locks/fixture.lock.json').exists()


def test_final_frozen_five_shot_success_records_inputs(five_shot_final_repository):
    from tinymath.eval import final_eval
    root, plan, _ = five_shot_final_repository
    observed = []
    def generate(prompts, params):
        observed.extend(prompts)
        return _final_generator(prompts, params)
    _, summary = final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(),
                                      generate_fn=generate)
    assert all(all(f'Synthetic example {i}' in p for i in range(5)) for p in observed)
    assert json.loads(summary.read_text())['fewshot_inputs'] == plan['fewshot_inputs']


def test_final_five_shot_change_during_run_retains_failed_attempt(five_shot_final_repository):
    from tinymath.eval import final_eval
    root, _, _ = five_shot_final_repository
    def generate(prompts, params):
        (root / final_eval.FEWSHOT_INPUTS['ids']).write_text(
            json.dumps([f'exemplar_{i}' for i in range(1, 6)]))
        return _final_generator(prompts, params)
    with pytest.raises(final_eval.FinalEvalRefused, match='five-shot input'):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(), generate_fn=generate)
    journal = json.loads((root / 'results/final/model_only/.locks/fixture.lock.json').read_text())
    assert journal['attempts']['0']['status'] == 'failed'


def test_final_exemplar_change_during_loading_refuses_before_test_read(
    five_shot_final_repository, monkeypatch,
):
    from tinymath.eval import final_eval
    root, _, reader = five_shot_final_repository
    original = final_eval._fewshot
    def changing_load(path):
        examples = original(path)
        with (root / final_eval.FEWSHOT_INPUTS['training']).open('a') as stream:
            stream.write('\n')
        return examples
    monkeypatch.setattr(final_eval, '_fewshot', changing_load)
    generate = Mock()
    with pytest.raises(final_eval.FinalEvalRefused, match='five-shot input'):
        final_eval.run_final('fixture', 0, root=root, tokenizer=Tokenizer(), generate_fn=generate)
    reader.assert_not_called()
    generate.assert_not_called()
    journal = json.loads((root / 'results/final/model_only/.locks/fixture.lock.json').read_text())
    assert journal['attempts']['0']['status'] == 'failed'
@pytest.mark.parametrize("missing,passed", [(0, True), (3, True), (4, False), (100, False)])
def test_engine_agreement_missing_pairs_never_agree(missing, passed):
    from tinymath.eval.engine_agreement import compare_rows

    items = [{"id": f"fixture_{i}", "prompt_sha256": "fixture"} for i in range(100)]
    rows = [{"id": row["id"], "prompt_hash": "fixture",
             "raw_output": "No final marker" if i < missing else r"\boxed{12}"}
            for i, row in enumerate(items)]
    report = compare_rows(items, rows, rows)
    assert report["agreeing"] == 100 - missing
    assert report["passed"] is passed
    assert len(report["disagreeing_ids"]) == missing
    assert len(report["missing_extraction_ids"]["hf"]) == missing


@pytest.mark.parametrize("tamper", ["order", "duplicate", "prompt", "count"])
def test_engine_agreement_rejects_mismatched_inputs(tamper):
    from tinymath.eval.engine_agreement import compare_rows

    items = [{"id": f"fixture_{i}", "prompt_sha256": "fixture"} for i in range(100)]
    rows = [{"id": r["id"], "prompt_hash": "fixture", "raw_output": r"\boxed{12}"}
            for r in items]
    other = [dict(r) for r in rows]
    if tamper == "order":
        other.reverse()
    elif tamper == "duplicate":
        other[1] = dict(other[0])
    elif tamper == "prompt":
        other[1]["prompt_hash"] = "changed"
    else:
        other.pop()
    with pytest.raises(ValueError):
        compare_rows(items, rows, other)


def test_engine_agreement_vllm_uses_cuda_safe_spawn(monkeypatch):
    import os

    from tinymath.eval.engine_agreement import configure_engine_process

    monkeypatch.setenv("VLLM_WORKER_MULTIPROC_METHOD", "fork")
    configure_engine_process("hf")
    assert os.environ["VLLM_WORKER_MULTIPROC_METHOD"] == "fork"
    configure_engine_process("vllm")
    assert os.environ["VLLM_WORKER_MULTIPROC_METHOD"] == "spawn"
    with pytest.raises(ValueError):
        configure_engine_process("unknown")


def test_engine_agreement_receipt_binds_predictions_and_config(tmp_path):
    import hashlib
    from dataclasses import asdict, replace

    from tinymath.eval.engine_agreement import compare_outputs, digest_json
    from tinymath.eval.evaluator import EvalConfig

    cfg = EvalConfig("agreement_fixture", "agreement", "HuggingFaceTB/SmolLM2-360M-Instruct",
                     "a" * 40, "zero_shot", "gsm8k_val", 0, engine="hf", n_items=100)
    prompt = "Synthetic fixture prompt"
    request = {"source_commit": "b" * 40, "config": asdict(cfg), "source_hashes": {},
               "items": [{"id": f"fixture_{i}", "prompt": prompt,
                          "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                          "token_ids_sha256": "fixture"} for i in range(100)]}
    for engine in ("hf", "vllm"):
        directory = tmp_path / engine
        directory.mkdir()
        records = [{"id": r["id"], "prompt_hash": r["prompt_sha256"],
                    "raw_output": r"\boxed{12}"} for r in request["items"]]
        path = directory / "predictions.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in records))
        receipt = {"status": "passed", "engine": engine, "n": 100,
                   "config": asdict(replace(cfg, engine=engine)),
                   "request_sha256": digest_json(request),
                   "predictions_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        (directory / "receipt.json").write_text(json.dumps(receipt))
    assert compare_outputs(request, tmp_path / "hf", tmp_path / "vllm")["passed"]
    path = tmp_path / "hf/predictions.jsonl"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="hash"):
        compare_outputs(request, tmp_path / "hf", tmp_path / "vllm")


@pytest.mark.parametrize("text", [
    r"\boxed{answer}", r"\boxed{number}", r"\boxed{x}", r"\boxed{NaN}",
    r"\boxed{inf}", r"\boxed{1/0}", r"\boxed{2+3}",
    "The final answer is answer", "The final answer is number", "The final answer is x",
    r"\boxed{12} then \boxed{answer}", r"\boxed{12} then \boxed{}",
    r"\boxed{answer} then The final answer is 12", "Final numerical answer: 12",
])
def test_agreement_guard_preserves_strict_selection_and_rejects_junk(text):
    from tinymath.eval.engine_agreement import strict_numeric_extraction

    assert strict_numeric_extraction(text) is None


@pytest.mark.parametrize("text,expected", [
    (r"\boxed{\frac{1}{2}}", r"\frac{1}{2}"),
    (r"\boxed{$1,350}", "1350"), ("final answer is 54 minutes.", "54"),
    ("THE FINAL ANSWER IS: -1.5e+2", "-1.5e+2"), (r"\boxed{0}", "0"),
    (r"\boxed{3/4}", "3/4"), (r"\boxed{answer} then \boxed{12}", "12"),
    (r"\boxed{12} then \boxed{unfinished", "12"),
])
def test_agreement_guard_reuses_real_numeric_grammar(text, expected):
    from tinymath.eval.engine_agreement import strict_numeric_extraction

    assert strict_numeric_extraction(text) == expected


def test_t26_7224_placeholder_pair_no_longer_agrees():
    from tinymath.eval.engine_agreement import compare_rows

    items = [{"id": f"synthetic_{i}", "prompt_sha256": "fixture"} for i in range(100)]
    items[0]["id"] = "gsm8k_train_7224"
    # Synthetic text reproduces the actual selected placeholder, not the question.
    rows = [{"id": r["id"], "prompt_hash": "fixture",
             "raw_output": r"End in the form \boxed{answer}." if i == 0 else "No marker"}
            for i, r in enumerate(items)]
    report = compare_rows(items, rows, rows)
    assert report["agreeing"] == 0 and report["agreement"] == 0
    assert len(report["disagreeing_ids"]) == 100
    assert report["invalid_numeric_extraction_ids"] == {
        "hf": ["gsm8k_train_7224"], "vllm": ["gsm8k_train_7224"]}
    assert report["passed"] is False


def test_agreement_guard_does_not_change_identical_normalized_comparison():
    from tinymath.eval.engine_agreement import compare_rows

    items = [{"id": f"synthetic_{i}", "prompt_sha256": "fixture"} for i in range(100)]
    left = [{"id": r["id"], "prompt_hash": "fixture", "raw_output": r"\boxed{1/2}"}
            for r in items]
    right = [{**r, "raw_output": r"\boxed{0.5}"} for r in left]
    assert compare_rows(items, left, right)["agreeing"] == 0


def test_t26_triage_categories_keep_truncation_separate():
    from tinymath.eval.t26_triage import classify, diagnostic_flexible, first_divergence

    def record(text, finish="stop"):
        return {"raw_output": text, "finish_reason": finish}

    assert classify(record(r"\boxed{5}", "length"))["category"] == "strict_ok"
    echo = classify(record(r"\boxed{answer}", "length"))
    assert echo["category"] == "placeholder_echo" and echo["truncated"]
    assert classify(record("Loop", "length"))["category"] == "truncated"
    assert classify(record("Final numerical answer: 5"))["category"] == "alt_marker"
    assert classify(record("Unmarked five"))["category"] == "no_marker"
    value, candidates = diagnostic_flexible("Final numerical answer: 30 + 8 + 12 = 54 minutes")
    assert str(value) == "54" and candidates == 4
    assert first_divergence("same", "same") is None
    assert first_divergence("abc", "abd") == 2
    assert first_divergence("Ã©", "Ã©x") == 1


def test_t26_triage_required_metric_is_not_raw_or_flexible_agreement():
    from tinymath.eval.t26_triage import triage_rows

    items = [{"id": f"synthetic_{i}", "prompt_sha256": "fixture"} for i in range(100)]
    rows = [{"id": r["id"], "prompt_hash": "fixture", "finish_reason": "stop",
             "raw_output": "Final numerical answer: 5", "n_output_tokens": 6} for r in items]
    per_item, summary = triage_rows(items, rows, rows)
    assert summary["REQUIRED_strict_agree_over_all"] == "0/100"
    assert summary["DIAG_text_identical"] == summary["DIAG_flex_agree_over_all"] == 100
    assert summary["engine_category_counts"]["hf"]["alt_marker"] == 100
    assert all(r["prompt_hash_match"] for r in per_item)
    bad = [{**r, "prompt_hash": "changed"} for r in rows]
    with pytest.raises(ValueError, match="prompt hashes"):
        triage_rows(items, rows, bad)


def test_t26_triage_cli_keeps_reports_separate_and_refuses_overwrite(tmp_path, monkeypatch):
    import sys

    from tinymath.eval import t26_triage

    items = [{"id": f"synthetic_{i}", "prompt_sha256": "fixture"} for i in range(100)]
    records = [{"id": r["id"], "prompt_hash": "fixture", "finish_reason": "stop",
                "raw_output": r"\boxed{answer}", "n_output_tokens": 6} for r in items]
    request, hf, vl = [tmp_path / name for name in ("request.json", "hf.jsonl", "vl.jsonl")]
    request.write_text(json.dumps({"items": items}))
    for path in (hf, vl):
        path.write_text("".join(json.dumps(row) + "\n" for row in records))
    # Real receipt binding is exercised by the agreement receipt test above.
    verified = []
    monkeypatch.setattr(t26_triage, "compare_outputs", lambda *args: verified.append(args))
    out = tmp_path / "triage"
    monkeypatch.setattr(sys, "argv", ["triage", "--request", str(request), "--hf", str(hf),
                                    "--vllm", str(vl), "--out", str(out)])
    t26_triage.main()
    assert len(verified) == 1
    summary = json.loads((out / "summary.json").read_text())
    assert summary["REQUIRED_strict_agree_over_all"] == "0/100"
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    assert "raw_output" not in (out / "per_item.csv").read_text()
    with pytest.raises(FileExistsError):
        t26_triage.main()
    assert before == {p.name: p.read_bytes() for p in out.iterdir()}


@pytest.mark.parametrize("value,expected", [
    ("nan", None), ("inf", None), ("1_000", None),
    ("Ù£", "3"), ("ï¼‘ï¼’", "12"), ("1e5", "100000"),
])
def test_t26_requested_numeric_parser_inputs(value, expected):
    from tinymath.eval.engine_agreement import strict_numeric_extraction
    from tinymath.eval.scorer import _numeric_value

    parsed = _numeric_value(value)
    assert (str(parsed) if parsed is not None else None) == expected
    selected = strict_numeric_extraction(r"\boxed{" + value + "}")
    # Preserve the existing scorer's Unicode-digit and exponent grammar.
    assert selected == (value if expected is not None else None)


def test_t26_id_alignment_error_precedes_extraction(monkeypatch):
    from tinymath.eval import engine_agreement

    items = [{"id": f"synthetic_{i}", "prompt_sha256": "fixture"} for i in range(100)]
    rows = [{"id": r["id"], "prompt_hash": "fixture", "raw_output": r"\boxed{12}"}
            for r in items]
    other = list(reversed(rows))
    extract = Mock()
    monkeypatch.setattr(engine_agreement, "strict_numeric_extraction", extract)
    with pytest.raises(ValueError, match="HF/vLLM row IDs must align before pairing"):
        engine_agreement.compare_rows(items, rows, other)
    extract.assert_not_called()


def test_hf_record_only_sinks_preserve_results_and_emit_python_ints(monkeypatch):
    torch = ModuleType('torch')
    torch.cuda = SimpleNamespace(is_available=lambda: True)
    torch.float16 = 'float16'
    torch.inference_mode = contextlib.nullcontext
    transformers = ModuleType('transformers')
    model = Mock(device='cuda:0', generation_config=SimpleNamespace(eos_token_id=[99]))
    model.generate.return_value = np.array([[0, 0, 7, 10, 99, 99], [8, 9, 10, 20, 21, 99]])
    transformers.AutoModelForCausalLM = SimpleNamespace(from_pretrained=Mock(return_value=model))
    transformers.GenerationConfig = Mock(side_effect=lambda **kwargs: kwargs)
    monkeypatch.setitem(sys.modules, 'torch', torch)
    monkeypatch.setitem(sys.modules, 'transformers', transformers)

    class Batch(dict):
        def to(self, device):
            return self

    class BatchTokenizer(Tokenizer):
        pad_token_id = 0

        def __call__(self, texts, **kwargs):
            return Batch(input_ids=np.array([[0, 0, 7], [8, 9, 10]]),
                         attention_mask=np.array([[0, 0, 1], [1, 1, 1]]))

    tokenizer = BatchTokenizer()
    params = {'seed': 0, 'max_new_tokens': 512}
    baseline = generation.make_generator(config(), tokenizer, tokenizer_revision=config().revision)
    expected = baseline(['first', 'second'], params)
    inputs, outputs = [], []
    observed = generation.make_generator(
        config(), tokenizer, tokenizer_revision=config().revision,
        input_token_sink=lambda ids, pad: inputs.append((ids, pad)),
        output_token_sink=outputs.append,
    )
    assert observed(['first', 'second'], params) == expected
    assert inputs == [((7,), 2), ((8, 9, 10), 0)]
    assert outputs == [(10, 99), (20, 21, 99)]
    assert [row.n_tokens for row in expected] == [2, 3]  # Includes the first EOS.
    assert all(type(x) is int for ids in outputs for x in ids)
    assert all(type(x) is int for ids, _ in inputs for x in ids)
    assert all(type(pad) is int for _, pad in inputs)
    with pytest.raises(TypeError):
        outputs[0][0] = 1


def test_vllm_record_only_sinks_preserve_results_and_emit_python_ints(monkeypatch):
    module = ModuleType('vllm')
    llm = Mock()
    llm.generate.return_value = [SimpleNamespace(
        prompt_token_ids=np.array([i, i + 1], dtype=np.int32),
        outputs=[SimpleNamespace(text=str(i), finish_reason='stop',
                                 token_ids=np.array([i + 10, 99], dtype=np.int64))],
    ) for i in (1, 3)]
    module.LLM = Mock(return_value=llm)
    module.SamplingParams = Mock(side_effect=lambda **kwargs: kwargs)
    monkeypatch.setitem(sys.modules, 'vllm', module)
    cfg = config(engine='vllm')
    baseline = generation.make_generator(cfg, Tokenizer(), tokenizer_revision=cfg.revision)
    params = {'seed': 0, 'max_new_tokens': 512}
    expected = baseline(['first', 'second'], params)
    inputs, outputs = [], []
    observed = generation.make_generator(
        cfg, Tokenizer(), tokenizer_revision=cfg.revision,
        input_token_sink=lambda ids, pad: inputs.append((ids, pad)),
        output_token_sink=outputs.append,
    )
    assert observed(['first', 'second'], params) == expected
    assert inputs == [((1, 2), 0), ((3, 4), 0)]
    assert outputs == [(11, 99), (13, 99)]
    assert all(row.n_tokens == 2 for row in expected)
    assert all(type(x) is int for ids in outputs for x in ids)
    assert all(type(x) is int for ids, _ in inputs for x in ids)


def self_agreement_fixture_request():
    import hashlib
    from dataclasses import asdict

    from tinymath.eval.self_agreement import token_hash

    items = []
    for i in range(100):
        prompt = f'Synthetic self-agreement fixture {i}'
        items.append({'id': f'fixture_{i}', 'prompt': prompt,
                      'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
                      'token_ids_sha256': token_hash((1000 + i,))})
    return {'source_commit': 'c' * 40, 'config': asdict(config(n_items=100, batch_size=4)),
            'items': items, 'source_hashes': {}}


@pytest.mark.parametrize('engine', ['hf', 'vllm'])
def test_self_agreement_sessions_reuse_model_and_map_shuffled_ids(engine):
    from tinymath.eval.self_agreement import collect_session
    from tinymath.eval.self_agreement_analysis import aligned

    request = self_agreement_fixture_request()
    inputs = {row['prompt']: i for i, row in enumerate(request['items'])}
    sizes = []

    def make(cfg, *, input_token_sink, output_token_sink):
        def generate(texts, params):
            sizes.append(len(texts))
            for text in texts:
                input_token_sink((1000 + inputs[text],), 0)
                output_token_sink((3, 2))
            return [evaluator.GenResult(r'\boxed{3}', 'stop', 2) for _ in texts]
        return generate

    factory, reset = Mock(side_effect=make), Mock()
    plan, runs = collect_session(request, engine, factory, reset_seed=reset)
    factory.assert_called_once()
    assert reset.call_count == 4
    ids = [r['id'] for r in request['items']]
    assert sizes == [4] * 50 + [1] * 100 + [4] * 25
    prefix = 'H' if engine == 'hf' else 'V'
    assert [r['id'] for r in runs[prefix + '2']] == ids
    shuffled = runs[prefix + '3']
    assert [r['id'] for r in shuffled] == plan['shuffled_ids'] != ids
    assert [r['id'] for r in aligned(plan, shuffled)] == ids
    assert [r['input_token_ids'] for r in aligned(plan, shuffled)] == [
        (1000 + i,) for i in range(100)]


def test_self_agreement_eos_normalization_does_not_change_raw_counts():
    from tinymath.eval.self_agreement_analysis import normalize_generated_ids

    left, right = (8, 2), (8,)
    assert normalize_generated_ids(left) == normalize_generated_ids(right) == (8,)
    assert left == (8, 2) and len(left) == 2
    assert normalize_generated_ids((2, 8, 2)) == (2, 8)
    assert normalize_generated_ids((8, 2, 2)) == (8, 2)  # Remove exactly one terminal EOS.


@pytest.mark.parametrize('bad', [[1, 2], (True,), (np.int64(1),)])
def test_self_agreement_capture_rejects_mutable_or_non_python_tokens(bad):
    from tinymath.eval.self_agreement import TokenCapture

    with pytest.raises(ValueError, match='immutable tuples'):
        TokenCapture.checked(bad)


@pytest.mark.parametrize('counts,same_gpu,expected,reason', [
    ((100, 100, 100, 100, 100, 100, 83), True, 'R2', None),
    ((100, 100, 97, 97, 97, 97, 93), True, 'R2', None),
    ((99, 100, 100, 100, 100, 100, 83), False, 'R3', 'replay-nondeterministic'),
    ((100, 99, 100, 100, 100, 100, 83), True, 'R3', 'replay-nondeterministic'),
    ((99, 99, 80, 80, 80, 80, 0), False, 'R3', 'replay-nondeterministic'),
    ((100, 100, 100, 100, 100, 100, 83), False, 'R3', 'hardware-confounded'),
    ((100, 100, 93, 93, 100, 100, 100), True, 'R1', None),
    ((100, 100, 100, 100, 93, 93, 100), True, 'R1', None),
    ((100, 100, 90, 90, 100, 100, 83), False, 'R1', None),
    ((100, 100, 90, 100, 100, 90, 83), True, 'R3', 'inconclusive'),
    ((100, 100, 93, 94, 100, 100, 0), True, 'R3', 'inconclusive'),
    ((100, 100, 97, 97, 97, 97, 94), True, 'R3', 'inconclusive'),
    ((100, 100, 96, 96, 96, 96, 0), True, 'R3', 'inconclusive'),
    ((100, 100, 100, 100, 100, 100, 100), False, 'R3', 'inconclusive'),
])
def test_self_agreement_rules_mechanical_and_no_fp32(counts, same_gpu, expected, reason):
    from tinymath.eval.self_agreement_analysis import decision_rules
    from tinymath.eval.stats import wilson_ci

    def metric(count):
        return {'identical': count, 'rate': count / 100, 'wilson95': list(wilson_ci(count, 100))}

    metrics = dict(zip(('D_H', 'D_V', 'B_H', 'B_V', 'O_H', 'O_V', 'X'), map(metric, counts)))
    result = decision_rules(metrics, gpu_names={
        'hf': 'Synthetic A', 'vllm': 'Synthetic A' if same_gpu else 'Synthetic B'})
    assert result['rule'] == expected and result['reason'] == reason
    assert result['nondeterministic_engines'] == [
        engine for engine, count in zip(('hf', 'vllm'), counts[:2]) if count < 100]
    if expected == 'R3':
        assert 'separate pre-registration' in result['next']


def test_self_agreement_no_launch_fails_before_gpu_or_io(tmp_path):
    from tinymath.eval.self_agreement import run_authorized_session

    with pytest.raises(PermissionError, match='LAUNCH'):
        run_authorized_session({}, 'hf', tmp_path / 'never', authorization=None,
                               prereg=tmp_path / 'missing', prereg_sha256='bad',
                               generation_config_file=tmp_path / 'missing', source_commit='x')
    assert not (tmp_path / 'never').exists()


def synthetic_self_agreement_runs():
    from tinymath.eval.self_agreement import build_plan, token_hash

    request = self_agreement_fixture_request()
    plan = build_plan(request)
    records = [{
        'id': item['id'], 'prompt_hash': item['prompt_sha256'],
        'input_token_ids': (1000 + i,), 'input_token_ids_sha256': item['token_ids_sha256'],
        'generated_token_ids': (3, 2), 'generated_token_ids_sha256': token_hash((3, 2)),
        'raw_output': r'\boxed{3}', 'finish_reason': 'stop', 'n_output_tokens': 2,
    } for i, item in enumerate(request['items'])]
    runs = {arm: [dict(row) for row in records]
            for arm in ('H0', 'H1', 'H2', 'V0', 'V1', 'V2')}
    by_id = {row['id']: row for row in records}
    for arm in ('H3', 'V3'):
        runs[arm] = [dict(by_id[key]) for key in plan['shuffled_ids']]
    return plan, runs


def test_self_agreement_analysis_synthetic_only_and_missing_arm_refused():
    from tinymath.eval.self_agreement_analysis import analyze

    plan, runs = synthetic_self_agreement_runs()
    originals = {'hf': runs['H0'], 'vllm': runs['V0']}
    receipts = {e: {'gpu_name': 'Synthetic GPU'} for e in ('hf', 'vllm')}
    report = analyze(plan, runs, originals, session_receipts=receipts)
    assert set(report['primary']) == {'B_H', 'B_V', 'O_H', 'O_V', 'D_H', 'D_V', 'X'}
    assert all(metric['identical'] == 100 for metric in report['primary'].values())
    assert report['decision']['rule'] == 'R3'
    assert report['secondary']['O_V']['normalized_generated_token_identical'] == 100
    assert 'BL-0007 remains open' in report['gate_state']
    with pytest.raises(ValueError, match='eight frozen arms'):
        analyze(plan, {k: v for k, v in runs.items() if k != 'H1'}, originals,
                session_receipts=receipts)


@pytest.mark.parametrize('engine,prefix', [('hf', 'H'), ('vllm', 'V')])
def test_self_agreement_receipt_hash_and_shuffled_order_guard(tmp_path, engine, prefix):
    from tinymath.eval.engine_agreement import digest_json
    from tinymath.eval.self_agreement_analysis import load_session

    plan, runs = synthetic_self_agreement_runs()
    arms = {}
    for arm in (prefix + str(i) for i in range(4)):
        path = tmp_path / (arm + '.jsonl')
        write_jsonl(path, runs[arm])
        arms[arm] = {'sha256': sha256_file(path), 'outer_batch_size': plan['arms'][arm],
                     'submitted_ids': [r['id'] for r in runs[arm]]}
    receipt = {'status': 'complete', 'engine': engine, 'gpu_name': 'Synthetic GPU',
               'plan_sha256': digest_json(plan),
               'prereg_sha256': 'frozen', 'source_commit': 'c' * 40, 'arms': arms}
    (tmp_path / 'receipt.json').write_text(json.dumps(receipt))
    loaded = load_session(plan, tmp_path, engine, prereg_sha256='frozen', source_commit='c' * 40)
    assert [r['id'] for r in loaded[prefix + '3']] == plan['shuffled_ids']
    receipt['arms'][prefix + '2']['outer_batch_size'] = 4
    (tmp_path / 'receipt.json').write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match='outer batch size'):
        load_session(plan, tmp_path, engine, prereg_sha256='frozen', source_commit='c' * 40)
    receipt['arms'][prefix + '2']['outer_batch_size'] = 1
    (tmp_path / 'receipt.json').write_text(json.dumps(receipt))
    path = tmp_path / (prefix + '3.jsonl')
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(ValueError, match='Prediction file changed|prediction file changed'):
        load_session(plan, tmp_path, engine, prereg_sha256='frozen', source_commit='c' * 40)


def test_self_agreement_primary_uses_tokens_even_when_text_matches():
    from tinymath.eval.self_agreement import token_hash
    from tinymath.eval.self_agreement_analysis import analyze

    plan, runs = synthetic_self_agreement_runs()
    # Keep every raw text identical; change only V-side observed generated IDs.
    for arm in ('V0', 'V1', 'V2', 'V3'):
        for row in runs[arm]:
            row['generated_token_ids'] = (4, 2)
            row['generated_token_ids_sha256'] = token_hash((4, 2))
    receipts = {e: {'gpu_name': 'Synthetic GPU'} for e in ('hf', 'vllm')}
    report = analyze(plan, runs, {'hf': runs['H0'], 'vllm': runs['V0']},
                     session_receipts=receipts)
    assert report['primary']['X']['identical'] == 0
    assert report['primary']['X']['raw_text']['identical'] == 100
    assert report['primary']['X']['wilson95'][1] < .97
    assert report['primary']['X']['raw_text']['wilson95'][1] == pytest.approx(1)
    assert report['decision']['rule'] == 'R2'


@pytest.mark.parametrize('self_count,otherwise', [(100, 'R2'), (80, 'R1')])
def test_self_agreement_hardware_gate_only_blocks_r2_and_keeps_x(self_count, otherwise):
    from tinymath.eval.self_agreement import token_hash
    from tinymath.eval.self_agreement_analysis import analyze

    plan, runs = synthetic_self_agreement_runs()
    for arm in ('V0', 'V1', 'V2', 'V3'):
        for row in runs[arm]:
            row['generated_token_ids'] = (4, 2)
            row['generated_token_ids_sha256'] = token_hash((4, 2))
    if self_count == 80:
        for arm in ('H2', 'V2'):
            for row in runs[arm][:20]:
                row['generated_token_ids'] = (5, 2)
                row['generated_token_ids_sha256'] = token_hash((5, 2))
    originals = {'hf': runs['H0'], 'vllm': runs['V0']}
    same = {e: {'gpu_name': 'Synthetic A'} for e in ('hf', 'vllm')}
    assert analyze(plan, runs, originals, session_receipts=same)['decision']['rule'] == otherwise
    mixed = {'hf': {'gpu_name': 'Synthetic A'}, 'vllm': {'gpu_name': 'Synthetic B'}}
    report = analyze(plan, runs, originals, session_receipts=mixed)
    assert report['decision']['rule'] == ('R3' if self_count == 100 else 'R1')
    assert report['decision']['reason'] == ('hardware-confounded' if self_count == 100 else None)
    assert report['primary']['X']['identical'] == 0
    assert report['primary']['X']['raw_text']['identical'] == 100


def test_self_agreement_missing_gpu_receipt_is_not_guessed():
    from tinymath.eval.self_agreement_analysis import analyze

    plan, runs = synthetic_self_agreement_runs()
    with pytest.raises(ValueError, match='gpu_name'):
        analyze(plan, runs, {'hf': runs['H0'], 'vllm': runs['V0']},
                session_receipts={'hf': {'gpu_name': 'Synthetic GPU'}, 'vllm': {}})


def test_self_agreement_primary_normalizes_one_terminal_eos_only():
    from tinymath.eval.self_agreement import token_hash
    from tinymath.eval.self_agreement_analysis import analyze

    plan, runs = synthetic_self_agreement_runs()
    for arm in ('V0', 'V1', 'V2', 'V3'):
        for row in runs[arm]:
            row['generated_token_ids'] = (3,)  # API omits a terminal EOS in this fixture.
            row['generated_token_ids_sha256'] = token_hash((3,))
            row['n_output_tokens'] = 1
    receipts = {e: {'gpu_name': 'Synthetic GPU'} for e in ('hf', 'vllm')}
    report = analyze(plan, runs, {'hf': runs['H0'], 'vllm': runs['V0']},
                     session_receipts=receipts)
    assert report['primary']['X']['identical'] == 100
    assert report['primary']['X']['wilson95'] == report['primary']['X']['raw_text']['wilson95']
    assert runs['H0'][0]['n_output_tokens'] == 2 and runs['V0'][0]['n_output_tokens'] == 1


# Draft format-pilot fixtures. These do not authorize sampling or inference.
def test_format_pilot_exclusions_counterbalance_and_quota():
    from tinymath.eval.format_pilot import quota_guard, schedule, select_ids

    ids = [f'fixture_{i:03}' for i in range(100)]
    with pytest.raises(ValueError, match='inventory'):
        select_ids(ids, ids[:30])
    selected = select_ids(ids, ids[:30], inventory_complete=True)
    assert selected == select_ids(reversed(ids), ids[:30], inventory_complete=True)
    assert not set(selected).intersection(ids[:30])
    calls = schedule(selected)
    assert len(calls) == 48
    assert sum(len(c['ids']) for c in calls) == 192
    for start in range(0, len(calls), 2):
        a, b = calls[start:start + 2]
        assert a['ids'] == b['ids']
        assert (a['variant'], b['variant']) == (
            ('control', 'candidate') if a['block'] % 2 == 0 else ('candidate', 'control'))
    assert quota_guard(21600, accounting_confirmed=True,
                       formal_plan_reviewed=True)['status'] == 'NO_GO'
    assert quota_guard(22200)['status'] == 'NO_GO'
    assert quota_guard(22200, accounting_confirmed=True,
                       formal_plan_reviewed=True)['status'] == 'RESERVATION_SUFFICIENT_ONLY'
    assert not quota_guard(99999)['launch_authorized']


@pytest.mark.parametrize('ids', [['x'] * 100, ['x'], [''] * 100])
def test_format_pilot_refuses_ineligible_sample(ids):
    from tinymath.eval.format_pilot import select_ids

    with pytest.raises(ValueError):
        select_ids(ids, [], inventory_complete=True)


def _pilot_fixture():
    gold = {f'fixture_{i}': str(i) for i in range(48)}
    rows = [{'engine': e, 'variant': v, 'id': i,
             'raw_output': f'The final answer is {g}.',
             'finish_reason': 'stop', 'n_output_tokens': 9}
            for e in ('hf', 'vllm') for v in ('control', 'candidate') for i, g in gold.items()]
    return rows, gold


@pytest.mark.parametrize('hardware,outcome,eligible', [
    ({'hf': 'Tesla T4', 'vllm': 'Tesla T4'}, 'AWAITING_OR_FAILED_HUMAN_REVIEW', True),
    ({'hf': 'Tesla T4', 'vllm': 'A100'}, 'HARDWARE_CONFOUNDED_STOP_FOR_REVIEW', False),
    ({'hf': 'A100', 'vllm': 'A100'}, 'HARDWARE_DEVIATION_STOP_FOR_REVIEW', False),
    ({'hf': 'Tesla T4'}, 'INVALID_OR_INCOMPLETE', False),
])
def test_format_pilot_hardware_and_human_review(hardware, outcome, eligible):
    from tinymath.eval.format_pilot import analyze

    rows, gold = _pilot_fixture()
    report = analyze(rows, gold, hardware)
    assert report['outcome'] == outcome
    assert report['cross_engine_readiness_eligible'] == eligible
    assert report['cross_engine']['candidate']['matching_valid_pairs'] == 48
    assert not report['acceptance_evidence']
    assert report['paired_candidate_minus_control']['hf']['correct'][1] == (0.0, 0.0)


def test_format_pilot_harm_stop_has_priority_and_no_unapproved_extractor():
    from tinymath.eval.format_pilot import analyze

    rows, gold = _pilot_fixture()
    for row in rows:
        if row['engine'] == 'hf' and row['variant'] == 'candidate':
            row['raw_output'] = 'Final numerical answer: 999'
    report = analyze(rows, gold, {'hf': 'Tesla T4', 'vllm': 'Tesla T4'})
    assert report['outcome'] == 'CORRECTNESS_REGRESSION_STOP_FOR_REVIEW'
    assert report['paired_candidate_minus_control']['hf']['correct'] == (-1.0, (-1.0, -1.0))
    assert report['per_group']['hf_candidate']['valid'] == 0


def test_format_pilot_does_not_hide_missing_or_duplicate_results():
    from tinymath.eval.format_pilot import analyze

    rows, gold = _pilot_fixture()
    for invalid in (rows[:-1], rows + [rows[0]]):
        with pytest.raises(ValueError):
            analyze(invalid, gold, {'hf': 'Tesla T4', 'vllm': 'Tesla T4'})


def test_format_pilot_native_rendering_and_no_gold_fields():
    from tinymath.eval.format_pilot import CANDIDATE, PILOT_CONTROL, render_pair

    class Native:
        def apply_chat_template(self, messages, *, add_generation_prompt, tokenize):
            text = '|'.join(m['content'] for m in messages) + '|assistant'
            return self.encode(text, add_special_tokens=False) if tokenize else text

        def encode(self, text, *, add_special_tokens):
            assert not add_special_tokens
            return list(text.encode())

    packet = render_pair(Native(), 'Synthetic question?')
    assert PILOT_CONTROL.replace('{question}', 'Synthetic question?') in packet['control']['prompt']
    assert CANDIDATE.replace('{question}', 'Synthetic question?') in packet['candidate']['prompt']
    assert all(set(p) == {'prompt', 'prompt_sha256', 'input_token_ids'} for p in packet.values())


def test_runtime_source_audit_does_not_substitute_upstream_or_import_engines(monkeypatch, tmp_path):
    from tinymath.eval import runtime_source_audit as audit

    monkeypatch.setattr(audit.importlib.metadata, 'distribution', Mock(
        side_effect=audit.importlib.metadata.PackageNotFoundError('vllm')))
    assert audit.capture('vllm')['status'] == 'INCOMPLETE'
    target = tmp_path / 'transformers/generation/utils.py'
    target.parent.mkdir(parents=True)
    target.write_text('# synthetic installed source\n')
    dist = SimpleNamespace(version='5.20.2', locate_file=lambda p: tmp_path / p)
    monkeypatch.setattr(audit.importlib.metadata, 'distribution', Mock(return_value=dist))
    result = audit.capture('hf')
    assert result['status'] == 'SOURCE_CAPTURED_REVIEW_REQUIRED'
    assert len(result['files']['transformers/generation/utils.py']['sha256']) == 64
    assert not result['runtime_accessor_verified']
    dist.version = '0.0'
    assert audit.capture('hf')['status'] == 'INCOMPLETE'
    target.unlink()
    dist.version = '5.20.2'
    assert audit.capture('hf')['status'] == 'INCOMPLETE'


def test_format_pilot_catches_constant_numeric_value_despite_different_strings():
    from tinymath.eval.format_pilot import analyze

    rows, gold = _pilot_fixture()
    for row in rows:
        if row['variant'] == 'candidate':
            row['raw_output'] = 'The final answer is ' + ('1.0' if row['id'].endswith('0') else '1')
        else:
            row['raw_output'] = 'Final numerical answer: answer'
    result = analyze(rows, gold, {'hf': 'Tesla T4', 'vllm': 'Tesla T4'})
    assert result['outcome'] == 'QUALITY_RED_FLAG_STOP_FOR_REVIEW'
    assert result['per_group']['hf_candidate']['distinct_numeric_values'] == 1
    assert result['per_group']['hf_control']['placeholder_outputs'] == 48
    assert result['cross_engine']['control']['conditional_on_both_valid'] is None
    assert result['cross_engine']['candidate']['conditional_on_both_valid'] == 1.0


# Proposed canonical HF recovery; synthetic packets only, no launch approval.
def _canonical_packet(kind="pilot"):
    from tinymath.eval.canonical_hf import PROTOCOL, REVISION, SETTINGS

    n = 48 if kind == "pilot" else 100
    names = ("control", "candidate") if kind == "pilot" else ("selected",)
    import hashlib

    return {
        "protocol": PROTOCOL,
        "revision": REVISION,
        "kind": kind,
        "settings": dict(SETTINGS),
        "bindings": {},
        "items": [
            {
                "id": f"synthetic_{i}",
                **{
                    v: {
                        "prompt": "synthetic",
                        "prompt_sha256": hashlib.sha256(b"synthetic").hexdigest(),
                        "input_token_ids": [10, i + 20],
                    }
                    for v in names
                },
            }
            for i in range(n)
        ],
    }


@pytest.fixture
def controller_fixture(tmp_path, monkeypatch):
    """Real official scripts and synthetic handoff bytes in a private mini Git repo."""
    import os
    import subprocess

    from tinymath.eval import hf_prepare as hp

    root = tmp_path / "controller"
    root.mkdir()
    for folder in hp.COORD_DIRS:
        (root / folder).mkdir(parents=True, exist_ok=True)
    for name in ("common.py", "check_ready.py", "handoff.py"):
        shutil.copyfile(hp.ROOT / "scripts/coord" / name, root / "scripts/coord" / name)
    (root / "tasks.yaml").write_text(
        "defaults: {bootstrap_handoff: HO-01}\ntasks:\n"
        "  T2.5: {lead: rija}\n"
        "  T2.10: {lead: rija, needs: [T2.5], handoffs_in: [HO-06], decisions: [D20]}\n"
    )
    (root / "OWNERS.yaml").write_text("owners: {rija: [], rayyan: []}\n")
    (root / "DECISIONS.md").write_text("| D20 | fixture | fixture | DECIDED |\n")
    (root / "state/tasks/T2.5.yaml").write_text("status: done\n")
    (root / "gates/gates.yaml").write_text("gates: {}\n")
    (root / "handoffs/registry.yaml").write_text(
        "handoffs:\n"
        "  HO-01: {name: fixture, producer: rayyan, consumers: [rija], requires_ack: true}\n"
        "  HO-06: {name: fixture, producer: rayyan, consumers: [rija], requires_ack: true}\n"
    )
    (root / ".lead").write_text("rija\n")
    (root / ".gitignore").write_text("data/\n.lead\n__pycache__/\n")
    data = root / "data/splits"
    data.mkdir(parents=True)
    (data / "synthetic.txt").write_text("Synthetic fixture bytes; no benchmark data.")
    import hashlib

    directory_hash = hashlib.sha256()
    directory_hash.update(b"synthetic.txt")
    directory_hash.update(sha256_file(data / "synthetic.txt").encode())
    for hid in ("HO-01", "HO-06"):
        artifact = {"path": "data/splits", "sha256": directory_hash.hexdigest()}
        metadata = {"status": "READY", "published_by": "fixture-rayyan",
                    "published_at": "fixture-time", "acked_by": {"rija": "fixture-time"},
                    "artifacts": [artifact]}
        import yaml

        (root / f"handoffs/{hid}.md").write_text(
            "---\n" + yaml.safe_dump(metadata) + "---\nSynthetic fixture only.\n"
        )
    source = "src/tinymath/eval/hf_prepare.py"
    (root / source).parent.mkdir(parents=True)
    shutil.copyfile(hp.ROOT / source, root / source)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    git("init", "-q", "-b", "main")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "user.name", "Synthetic fixture")
    git("add", ".")
    git("commit", "-qm", "synthetic controller fixture")
    git("remote", "add", "origin", str(root))
    git("fetch", "-q", "origin")
    monkeypatch.setenv("TINYMATH_LEAD", "rija")
    monkeypatch.delenv("TINYMATH_SKIP_FETCH", raising=False)
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    request = _canonical_packet()
    template = json.loads(
        (hp.ROOT / "results/runs/t26-recovery/bindings-TEMPLATE.json").read_text()
    )
    request["bindings"] = {
        **template, "source_commit": git("rev-parse", "HEAD"),
        "sample_manifest_sha256": "a" * 64, "source_files": {source: sha256_file(root / source)},
        "controller_boundary": hp.CONTROLLER_BOUNDARY,
    }
    receipt = hp.controller_preflight(request, "synthetic-pilot-01", root=root)
    refs = {p: "SYNTHETIC-TEST-FREEZE-" + p for p in ("rija", "rayyan")}
    binding = {"controller_boundary": hp.CONTROLLER_BOUNDARY,
               "controller_preflight_sha256": hp.digest(receipt), "run_id": receipt["run_id"]}
    freeze = {"status": "FROZEN", "request_sha256": hp.digest(request), "approvals": refs,
              "resource_review": {"approved": True, "actual_accounting_confirmed": True,
                                  "whole_chain_plan_sha256": "b" * 64,
                                  "charged_multiplier": 1, "available_quota_seconds": 60000,
                                  "remaining_chain_reservation_seconds": 49200}, **binding}
    def human_records(stage, subject):
        return {p: {"human": p, "stage": stage, "reference": f"SYNTHETIC-TEST-{stage}-{p}",
                    "record_sha256": hp.digest({"synthetic": p, "stage": stage}),
                    "subject_sha256": subject} for p in ("rija", "rayyan")}

    freeze["human_authorizations"] = human_records(
        "FREEZE", hp.freeze_authorization_subject(freeze)
    )
    launch = {"stage": "LAUNCH", "request_sha256": hp.digest(request),
              "freeze_sha256": hp.digest(freeze),
              "approvals": {p: f"SYNTHETIC-TEST-LAUNCH-{p}" for p in refs}, **binding}
    launch["human_authorizations"] = human_records("LAUNCH", hp.digest(freeze))
    assert "TINYMATH_FINAL" not in os.environ or os.environ["TINYMATH_FINAL"] != "1"
    return SimpleNamespace(root=root, request=request, receipt=receipt, freeze=freeze,
                           launch=launch, git=git, data=data)


@pytest.fixture
def controller_analysis_fixture(controller_fixture, tmp_path):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    submission = hp.prepare_submission(f.request, f.receipt, f.freeze, f.launch,
                                       root=f.root, now=1000)
    payload = tmp_path / "analysis-evidence"
    payload.mkdir()
    for name, obj in {"request": f.request, "preflight": f.receipt, "freeze": f.freeze,
                      "launch": f.launch, "submission": submission}.items():
        (payload / (name + ".json")).write_text(json.dumps(obj))
    worker = {"request_sha256": hp.digest(f.request), "bindings": f.request["bindings"],
              "protocol": f.request["protocol"],
              "source_commit": f.request["bindings"]["source_commit"],
              "controller_boundary": hp.CONTROLLER_BOUNDARY, "run_id": f.receipt["run_id"],
              "controller_preflight_sha256": hp.digest(f.receipt),
              "submission_sha256": hp.digest(submission), "freeze_sha256": hp.digest(f.freeze),
              "authorization_sha256": hp.digest(f.launch), "worker_started_at": 1001}
    return SimpleNamespace(controller=f, payload=payload,
                           worker=json.loads(json.dumps(worker)), submission=submission)


@pytest.mark.parametrize("damage", ["missing", "stage", "human", "subject", "reference",
                                    "hash", "reused_reference", "reused_record", "scope"])
def test_human_stage_records_cannot_be_missing_or_reused(controller_fixture, damage):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    r = f.launch["human_authorizations"]["rija"]
    if damage == "missing":
        del f.launch["human_authorizations"]
    elif damage == "stage":
        r["stage"] = "FREEZE"
    elif damage == "human":
        r["human"] = "rayyan"
    elif damage == "subject":
        r["subject_sha256"] = hp.digest(f.request)
    elif damage == "reference":
        r["reference"] = "unmatched reference"
    elif damage == "hash":
        r["record_sha256"] = "not-a-record-hash"
    elif damage == "reused_reference":
        r["reference"] = f.freeze["human_authorizations"]["rija"]["reference"]
        f.launch["approvals"]["rija"] = r["reference"]
    elif damage == "reused_record":
        r["record_sha256"] = f.freeze["human_authorizations"]["rija"]["record_sha256"]
    else:
        f.freeze["resource_review"]["remaining_chain_reservation_seconds"] += 1
        f.launch["freeze_sha256"] = hp.digest(f.freeze)
        for record in f.launch["human_authorizations"].values():
            record["subject_sha256"] = hp.digest(f.freeze)
    with pytest.raises(PermissionError):
        hp.validate_controller_approvals(f.request, f.receipt, f.freeze, f.launch)


def test_human_joint_record_is_allowed_with_distinct_freeze_and_launch(controller_fixture):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    for stage, obj in (("FREEZE", f.freeze), ("LAUNCH", f.launch)):
        for p in ("rija", "rayyan"):
            obj["approvals"][p] = "SYNTHETIC-JOINT-" + stage
            record = obj["human_authorizations"][p]
            record["reference"] = obj["approvals"][p]
            record["record_sha256"] = hp.digest({"synthetic_joint": stage})
    f.launch["freeze_sha256"] = hp.digest(f.freeze)
    for record in f.launch["human_authorizations"].values():
        record["subject_sha256"] = hp.digest(f.freeze)
    hp.validate_controller_approvals(f.request, f.receipt, f.freeze, f.launch)


@pytest.mark.parametrize("field", ["controller_preflight_sha256", "submission_sha256",
                                   "authorization_sha256", "freeze_sha256", "run_id",
                                   "source_commit", "protocol", "controller_boundary",
                                   "request_sha256", "worker_started_at"])
def test_analysis_rejects_worker_receipt_not_bound_to_approved_controller(
    controller_analysis_fixture, field
):
    from tinymath.eval.hf_recovery import verify_controller_analysis_evidence

    f = controller_analysis_fixture
    f.worker[field] = None
    with pytest.raises(ValueError):
        verify_controller_analysis_evidence(f.controller.request, f.worker, f.payload)


def test_analysis_cannot_downgrade_controller_request_by_stripping_receipt_fields(
    controller_analysis_fixture,
):
    from tinymath.eval.hf_recovery import verify_controller_analysis_evidence

    f = controller_analysis_fixture
    for field in ("controller_boundary", "controller_preflight_sha256", "submission_sha256"):
        del f.worker[field]
    with pytest.raises(PermissionError, match="approved controller evidence"):
        verify_controller_analysis_evidence(f.controller.request, f.worker, None)


def test_analysis_rejects_changed_controller_verification_source(
    controller_analysis_fixture, monkeypatch
):
    from tinymath.eval import hf_recovery as hr

    f = controller_analysis_fixture
    original = hr.file_hash
    monkeypatch.setattr(hr, "file_hash", lambda p: "0" * 64 if p.name == "hf_prepare.py"
                        else original(p))
    with pytest.raises(ValueError, match="frozen controller verification source"):
        hr.verify_controller_analysis_evidence(f.controller.request, f.worker, f.payload)


def test_analysis_uses_worker_start_not_later_analysis_clock_or_live_state(
    controller_analysis_fixture, monkeypatch
):
    from tinymath.eval import hf_prepare as hp
    from tinymath.eval.hf_recovery import verify_controller_analysis_evidence

    f = controller_analysis_fixture
    monkeypatch.setattr(hp.time, "time", lambda: 1000000)
    (f.controller.root / "blockers/new-after-completed-run.md").write_text("later fixture state")
    result = verify_controller_analysis_evidence(f.controller.request, f.worker, f.payload)
    assert result["validated_at_worker_start"] == 1001
    assert result["authorization_sha256"] == hp.digest(f.controller.launch)
    f.worker["worker_started_at"] = 1000 + hp.QUEUE_WINDOW_SECONDS + 1
    with pytest.raises(ValueError, match="stale"):
        verify_controller_analysis_evidence(f.controller.request, f.worker, f.payload)


def test_analysis_preserves_historical_local_receipts_without_controller_evidence():
    from tinymath.eval.hf_recovery import verify_controller_analysis_evidence

    worker = {"authorization_sha256": "historical-local",
              "controller_preflight_sha256": None, "submission_sha256": None}
    assert verify_controller_analysis_evidence(_canonical_packet(), worker, None) is None
    tagged = _canonical_packet()
    tagged["bindings"]["controller_boundary"] = None
    with pytest.raises(PermissionError, match="approved controller evidence"):
        verify_controller_analysis_evidence(tagged, worker, None)


@pytest.mark.parametrize("damage", ["missing_evidence", "mismatched_authorization"])
def test_analysis_cli_checks_approved_evidence_before_local_gold_access(
    controller_analysis_fixture, tmp_path, monkeypatch, damage
):
    from tinymath.data import loaders
    from tinymath.eval import hf_recovery as hr

    f = controller_analysis_fixture
    run = tmp_path / "returned-run"
    run.mkdir()
    predictions = run / "predictions.jsonl"
    predictions.write_text("synthetic incomplete transcript never read\n")
    worker = {**f.worker, "predictions_sha256": sha256_file(predictions),
              "status": "COMPLETE_NOT_GATE_ACCEPTANCE", "runtime": [{"synthetic": True}]}
    arguments = ["analysis", "--request", str(f.payload / "request.json"),
                 "--run", str(run), "--out", str(tmp_path / "analysis.json")]
    if damage == "mismatched_authorization":
        worker["authorization_sha256"] = "0" * 64
        arguments += ["--controller-evidence", str(f.payload)]
    (run / "receipt.json").write_text(json.dumps(worker))
    blocked_gold = Mock(side_effect=AssertionError("no gold access before evidence validation"))
    monkeypatch.setattr(loaders, "load_split", blocked_gold)
    monkeypatch.setattr(sys, "argv", arguments)
    with pytest.raises((PermissionError, ValueError)):
        hr.main()
    blocked_gold.assert_not_called()
    assert not (tmp_path / "analysis.json").exists()


def test_controller_real_checks_bind_bootstrap_and_ho06_without_exporting_bytes(controller_fixture):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    hp.validate_controller_preflight(f.request, f.receipt, root=f.root)
    assert [c["returncode"] for c in f.receipt["evidence"]["checks"]] == [0, 0]
    assert "handoffs/HO-01.md" in f.receipt["evidence"]["coordination"]["files"]
    assert "Synthetic fixture bytes" not in json.dumps(f.receipt)
    assert hp.prepare_submission(f.request, f.receipt, f.freeze, f.launch,
                                 root=f.root, now=1000)["submit_before"] == 1300


@pytest.mark.parametrize("damage", ["blocker", "bootstrap", "decision", "upstream",
                                    "script", "gate", "new_directory", "tag"])
def test_controller_rejects_all_changed_coordination_membership(controller_fixture, damage):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    paths = {"blocker": "blockers/BL-0099.md", "bootstrap": "handoffs/HO-01.md",
             "decision": "DECISIONS.md", "upstream": "state/tasks/T2.5.yaml",
             "script": "scripts/coord/common.py", "gate": "gates/gates.yaml"}
    if damage == "new_directory":
        (f.root / "blockers/new").mkdir()
    elif damage == "tag":
        f.git("tag", "synthetic-new-tag")
    else:
        (f.root / paths[damage]).write_text("changed synthetic coordination input")
    with pytest.raises(ValueError, match="coordination"):
        hp.validate_controller_preflight(f.request, f.receipt, root=f.root)


@pytest.mark.parametrize("damage", ["external_bytes", "external_missing", "blocked", "task_done",
                                    "revoked", "dirty", "skip_fetch", "lead", "source"])
def test_controller_fresh_official_revalidation_refuses_missing_or_blocked_inputs(
    controller_fixture, monkeypatch, damage
):
    import subprocess

    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    if damage == "external_bytes":
        (f.data / "synthetic.txt").write_text("changed external artifact")
    elif damage == "external_missing":
        shutil.rmtree(f.data)
    elif damage == "skip_fetch":
        monkeypatch.setenv("TINYMATH_SKIP_FETCH", "1")
    elif damage == "lead":
        monkeypatch.setenv("TINYMATH_LEAD", "rayyan")
    elif damage == "source":
        f.request["bindings"]["source_commit"] = "0" * 40
    elif damage == "dirty":
        (f.root / "DECISIONS.md").write_text("dirty source")
    else:
        if damage == "task_done":
            (f.root / "state/tasks/T2.10.yaml").write_text("status: done\n")
        elif damage == "blocked":
            (f.root / "blockers/BL-0099.md").write_text(
                "---\nid: BL-0099\nstatus: open\ntask: T2.10\nwaiting_on: rija\n---\nfixture\n"
            )
        else:
            p = f.root / "handoffs/HO-06.md"
            p.write_text(p.read_text().replace("status: READY", "status: REVOKED"))
        f.git("add", ".")
        f.git("commit", "-qm", "synthetic changed coordination")
        f.request["bindings"]["source_commit"] = f.git("rev-parse", "HEAD")
    with pytest.raises((ValueError, PermissionError, subprocess.CalledProcessError)):
        hp.controller_preflight(f.request, "synthetic-pilot-01", root=f.root)


@pytest.mark.parametrize("damage", ["task", "record_hash", "exit", "stdout_hash",
                                    "sample", "request", "extra"])
def test_controller_rejects_tampered_receipt_and_sample(controller_fixture, damage):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    if damage == "task":
        f.receipt["task"] = "T2.11"
    elif damage == "record_hash":
        f.receipt["evidence"]["HO06_record_sha256"] = "0" * 64
    elif damage == "exit":
        f.receipt["evidence"]["checks"][0]["returncode"] = 10
    elif damage == "stdout_hash":
        f.receipt["evidence"]["checks"][0]["stdout_sha256"] = "not-an-evidence-hash"
    elif damage == "sample":
        f.request["bindings"]["sample_manifest_sha256"] = "0" * 64
    elif damage == "request":
        f.request["items"][0]["control"]["input_token_ids"].append(999)
    else:
        f.receipt["gold_answer"] = "synthetic prohibited field"
    with pytest.raises(ValueError):
        hp.validate_controller_preflight(f.request, f.receipt, root=f.root)


def test_controller_fails_closed_when_network_fetch_cannot_confirm_current_main(
    controller_fixture, monkeypatch
):
    import subprocess

    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    real = hp._git

    def fail_fetch(root, *arguments):
        if arguments[0] == "fetch":
            raise subprocess.CalledProcessError(1, ["git", *arguments])
        return real(root, *arguments)

    monkeypatch.setattr(hp, "_git", fail_fetch)
    with pytest.raises(subprocess.CalledProcessError):
        hp.controller_preflight(f.request, "synthetic-pilot-01", root=f.root)


@pytest.mark.parametrize("damage", ["receipt", "boundary", "run", "request", "freeze",
                                    "approval", "resource", "nan", "stage"])
def test_controller_requires_exact_joint_two_stage_authorization(controller_fixture, damage):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    if damage in {"receipt", "boundary", "run"}:
        field = {"receipt": "controller_preflight_sha256", "boundary": "controller_boundary",
                 "run": "run_id"}[damage]
        f.launch[field] = "different"
    elif damage == "request":
        f.launch["request_sha256"] = "0" * 64
    elif damage == "freeze":
        f.launch["freeze_sha256"] = "0" * 64
    elif damage == "approval":
        f.launch["approvals"] = {"rija": "SYNTHETIC-TEST"}
    elif damage == "stage":
        f.launch["stage"] = "FREEZE"
    else:
        field = "approved" if damage == "resource" else "available_quota_seconds"
        f.freeze["resource_review"][field] = False if damage == "resource" else float("nan")
        f.launch["freeze_sha256"] = hp.digest(f.freeze)
    with pytest.raises(PermissionError):
        hp.prepare_submission(f.request, f.receipt, f.freeze, f.launch, root=f.root, now=1000)


@pytest.mark.parametrize("damage", ["run", "request", "launch", "future", "stale",
                                    "queue_window", "nan", "extra"])
def test_controller_one_run_submission_and_queue_freshness(controller_fixture, damage):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    submission = hp.prepare_submission(f.request, f.receipt, f.freeze, f.launch,
                                       root=f.root, now=1000)
    now = 1100
    if damage in {"run", "request", "launch"}:
        field = {"run": "run_id", "request": "request_sha256", "launch": "launch_sha256"}[damage]
        submission[field] = "different"
    elif damage == "future":
        now = 999
    elif damage == "stale":
        now = 1000 + hp.QUEUE_WINDOW_SECONDS + 1
    elif damage == "queue_window":
        submission["worker_start_before"] += 1
    elif damage == "nan":
        submission["issued_at"] = float("nan")
    else:
        submission["gold_answer"] = "synthetic prohibited field"
    with pytest.raises(ValueError):
        hp.validate_submission(f.request, f.receipt, f.freeze, f.launch, submission, now=now)


def test_controller_queue_wait_does_not_extend_submission_or_allow_regeneration(controller_fixture):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    s = hp.prepare_submission(f.request, f.receipt, f.freeze, f.launch, root=f.root, now=1000)
    hp.validate_submission(f.request, f.receipt, f.freeze, f.launch, s, now=5000)
    with pytest.raises(ValueError, match="submission window"):
        hp.validate_submission(f.request, f.receipt, f.freeze, f.launch, s, now=5000,
                               for_submission=True)


@pytest.mark.parametrize("damage", ["jsonl", "csv", "gold", "directory", "symlink", "duplicate"])
def test_controller_payload_refuses_locked_data_and_unbound_metadata(
    controller_fixture, tmp_path, damage
):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    s = hp.prepare_submission(f.request, f.receipt, f.freeze, f.launch, root=f.root, now=1000)
    payload = tmp_path / "payload"
    payload.mkdir()
    objects = {"request.json": f.request, "preflight.json": f.receipt, "freeze.json": f.freeze,
               "launch.json": f.launch, "submission.json": s}
    for name, obj in objects.items():
        (payload / name).write_text(json.dumps(obj))
    hp.validate_transfer_payload(payload, f.request, f.receipt, f.freeze, f.launch, s)
    if damage in {"jsonl", "csv"}:
        (payload / ("locked." + damage)).write_text("SYNTHETIC forbidden transfer fixture")
    elif damage == "directory":
        (payload / "data").mkdir()
    elif damage == "symlink":
        (payload / "leak.json").symlink_to(payload / "request.json")
    elif damage == "duplicate":
        p = payload / "freeze.json"
        p.write_text('{"approvals": "SYNTHETIC hidden unbound data",' + p.read_text()[1:])
    else:
        f.freeze["gold_answer"] = "SYNTHETIC forbidden metadata"
        (payload / "freeze.json").write_text(json.dumps(f.freeze))
    with pytest.raises(ValueError):
        hp.validate_transfer_payload(payload, f.request, f.receipt, f.freeze, f.launch, s)


def test_controller_worker_without_external_splits_retains_runtime_guards(
    controller_fixture, tmp_path, monkeypatch
):
    from tinymath.eval import canonical_hf as hf
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    s = hp.prepare_submission(f.request, f.receipt, f.freeze, f.launch, root=f.root)
    shutil.rmtree(f.data)
    monkeypatch.setattr(hf, "ROOT", f.root)
    monkeypatch.setattr(hf.platform, "python_version", lambda: "SYNTHETIC-wrong-runtime")
    model = Mock(side_effect=AssertionError("model import/construction must remain unreachable"))
    monkeypatch.setattr(hf, "make_hf", model)
    with pytest.raises(ValueError, match="installed Python differs"):
        hf.run(f.request, f.launch, tmp_path / "model", tmp_path / "tokenizer",
               tmp_path / f.receipt["run_id"], f.freeze, f.receipt, s)
    model.assert_not_called()


def test_controller_worker_never_silently_falls_back_when_receipt_is_missing(controller_fixture):
    from tinymath.eval.canonical_hf import run

    f = controller_fixture
    with pytest.raises(PermissionError, match="missing; no local fallback"):
        run(f.request, f.launch, f.root / "model", f.root / "tokenizer",
            f.root / "output", f.freeze)


@pytest.mark.parametrize("damage", ["used_marker", "external_changed", "window_expired"])
def test_controller_cli_one_shot_and_immediate_official_revalidation(
    controller_fixture, tmp_path, monkeypatch, damage
):
    import subprocess

    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    payload = tmp_path / "payload"
    payload.mkdir()
    for name, obj in {"request": f.request, "preflight": f.receipt,
                      "freeze": f.freeze, "launch": f.launch}.items():
        (payload / (name + ".json")).write_text(json.dumps(obj))
    monkeypatch.setattr(hp, "ROOT", f.root)
    hp.controller_main(["prepare-submission", "--payload", str(payload)])
    marker = (payload / "submission.json").read_bytes()
    if damage == "used_marker":
        with pytest.raises(SystemExit):
            hp.controller_main(["prepare-submission", "--payload", str(payload)])
    elif damage == "external_changed":
        (f.data / "synthetic.txt").write_text("changed synthetic artifact")
        with pytest.raises(subprocess.CalledProcessError):
            hp.controller_main(["check-submission", "--payload", str(payload)])
    else:
        at = json.loads(marker)["submit_before"] + 1
        monkeypatch.setattr(hp.time, "time", lambda: at)
        with pytest.raises(ValueError, match="submission window expired"):
            hp.controller_main(["check-submission", "--payload", str(payload)])
    assert (payload / "submission.json").read_bytes() == marker


def _canonical_factory(request):
    def generate(items):
        return [
            {
                "raw_output": "No explicit final declaration.",
                "input_token_ids": i["input_token_ids"],
                "generated_token_ids": [42, 2],
                "n_output_tokens": 2,
                "finish_reason": "stop",
                "left_pad_count": 0,
                "attention_mask": [1] * len(i["input_token_ids"]),
                "effective_generation": {
                    "do_sample": False, "eos_token_id": 2,
                    "model_kwargs": {
                        "use_cache": True,
                        "cache_class": "transformers.cache_utils.DynamicCache",
                    },
                },
            }
            for i in items
        ]

    return generate


def test_canonical_collection_counterbalance_calls_inputs_and_weak_model_replay():
    from tinymath.eval.canonical_hf import collect, replay_analysis

    resets = []
    factory = Mock(side_effect=_canonical_factory)
    rows, receipt = collect(_canonical_packet(), factory, resets.append)
    assert len(rows) == 96 and receipt["calls"] == 24
    assert len(resets) == 25 and set(resets) == {0}
    factory.assert_called_once()
    assert [r["variant"] for r in rows[:12:4]] == ["control", "candidate", "candidate"]
    rows, receipt = collect(_canonical_packet("replay"), _canonical_factory, lambda _: None)
    result = replay_analysis(rows)
    assert receipt["calls"] == 50 and len(rows) == 200
    assert result["fixed_condition_replay_passed"]
    assert result["exact_tokens"] == 100 and result["approved_numeric_matching_valid"] == 0
    assert not result["gate_a_passed"]
    rows[-1]["generated_token_ids"] = [43, 2]
    from tinymath.eval.canonical_hf import digest

    rows[-1]["generated_token_ids_sha256"] = digest([43, 2])
    assert not replay_analysis(rows)["fixed_condition_replay_passed"]


@pytest.mark.parametrize("mutation", ["gold", "settings", "hash", "tokens", "duplicate"])
def test_canonical_request_fails_closed(mutation):
    from tinymath.eval.canonical_hf import validate_request

    request = _canonical_packet()
    if mutation == "gold":
        request["items"][0]["gold_answer"] = "42"
    elif mutation == "settings":
        request["settings"]["batch_size"] = 1
    elif mutation == "hash":
        request["items"][0]["control"]["prompt"] = "changed"
    elif mutation == "tokens":
        request["items"][0]["control"]["input_token_ids"] = [True]
    else:
        request["items"][0]["id"] = request["items"][1]["id"]
    with pytest.raises(ValueError):
        validate_request(request)


@pytest.mark.parametrize("mutation", ["input", "count", "stop", "capture", "padding"])
def test_canonical_actual_output_rejection(mutation):
    from tinymath.eval.canonical_hf import collect

    def factory(request):
        base = _canonical_factory(request)

        def generate(items):
            rows = base(items)
            if mutation == "input":
                rows[0]["input_token_ids"] = [999]
            elif mutation == "count":
                rows[0]["n_output_tokens"] = 3
            elif mutation == "stop":
                rows[0]["finish_reason"] = "length"
            elif mutation == "capture":
                rows[0]["effective_generation"] = {}
            else:
                rows[0]["left_pad_count"] = -1
            return rows

        return generate

    with pytest.raises(ValueError):
        collect(_canonical_packet(), factory, lambda _: None)


def test_canonical_replay_rejects_changed_effective_settings():
    from tinymath.eval.canonical_hf import collect, replay_analysis

    rows, _ = collect(_canonical_packet("replay"), _canonical_factory, lambda _: None)
    rows[-1]["effective_generation_sha256"] = "different"
    with pytest.raises(ValueError, match="settings/token hash|conditions"):
        replay_analysis(rows)


def test_canonical_launch_guard_precedes_imports_and_files(tmp_path):
    from tinymath.eval.canonical_hf import run

    with pytest.raises(PermissionError):
        run(_canonical_packet(), {}, tmp_path / "model", tmp_path / "tokenizer", tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_canonical_resolved_observer_forwards_exact_objects_and_restores_on_failure():
    from tinymath.eval.canonical_hf import observe_decode

    inputs, events, forwarded = object(), [], []
    cfg = SimpleNamespace(to_dict=lambda: {"do_sample": False, "max_new_tokens": 512})
    processors, stops = [SimpleNamespace(penalty=1.0)], [SimpleNamespace(eos_token_id=[2])]

    class Model:
        def _sample(self, input_ids, *, generation_config, logits_processor, stopping_criteria):
            forwarded.append((input_ids, generation_config, logits_processor, stopping_criteria))
            return inputs

    model, original = Model(), Model._sample
    with observe_decode(model, events.append):
        assert (
            model._sample(
                inputs, generation_config=cfg, logits_processor=processors, stopping_criteria=stops
            )
            is inputs
        )
    assert forwarded == [(inputs, cfg, processors, stops)] and len(events) == 1
    assert Model._sample is original
    assert events[0]["model_kwargs"] == {"use_cache": None, "cache_class": None}
    assert events[0]["generation_config"]["do_sample"] is False
    assert events[0]["stopping_criteria"][0]["fields"]["eos_token_id"] == [2]
    with (
        pytest.raises(RuntimeError),
        observe_decode(model, lambda _: (_ for _ in ()).throw(RuntimeError())),
    ):
        model._sample(
            inputs, generation_config=cfg, logits_processor=processors, stopping_criteria=stops
        )
    assert Model._sample is original and len(forwarded) == 1


def test_hf_only_pilot_factorial_contrasts_no_cross_engine_screen():
    from tinymath.eval.hf_recovery import pilot_analysis

    gold = {f"synthetic_{i}": str(i) for i in range(48)}
    rows = [
        {
            "id": i,
            "variant": v,
            "raw_output": (
                f"Final numerical answer: {g}" if v == "control" else f"The final answer is {g}"
            ),
            "n_output_tokens": 10,
            "finish_reason": "stop",
        }
        for i, g in gold.items()
        for v in ("control", "candidate")
    ]
    r = pilot_analysis(rows, gold, human_quality_passed=True)
    assert r["cells"]["control_original"]["valid"] == 0
    assert r["cells"]["control_experimental"]["valid"] == 48
    assert r["cells"]["candidate_original"]["valid"] == 48
    contrasts = r["paired_contrasts"]["valid"]
    assert contrasts["prompt_effect_original_scorer"]["difference"] == 1
    assert contrasts["prompt_effect_experimental_scorer"]["difference"] == 0
    assert contrasts["interaction"]["difference"] == -1
    assert r["outcome"] == "CANDIDATE_FOR_JOINT_ADOPTION_REVIEW"
    assert r["cross_engine_readiness_screen"] is None
    assert not r["noninferiority_demonstrated"] and not r["production_adoption_allowed"]
    # Clear correctness harm overrides improved formatting.
    for row in rows:
        row["raw_output"] = (
            f"The final answer is {gold[row['id']]}"
            if row["variant"] == "control"
            else "The final answer is 999"
        )
    assert pilot_analysis(rows, gold)["outcome"] == "CORRECTNESS_HARM_STOP_FOR_REVIEW"


def test_hf_only_analysis_missing_pairs_and_inconclusive_default():
    from tinymath.eval.hf_recovery import pilot_analysis

    gold = {f"synthetic_{i}": str(i) for i in range(48)}
    rows = [
        {
            "id": i,
            "variant": v,
            "raw_output": "No final declaration.",
            "n_output_tokens": 10,
            "finish_reason": "stop",
        }
        for i in gold
        for v in ("control", "candidate")
    ]
    with pytest.raises(ValueError):
        pilot_analysis(rows[:-1], gold)
    assert (
        pilot_analysis(rows, gold, human_quality_passed=True)["outcome"]
        == "INCONCLUSIVE_RETAIN_ORIGINAL_PROMPT"
    )


def test_hf_preparation_stops_on_unattested_or_insufficient_exclusions():
    from tinymath.eval.hf_prepare import choose_ids

    ids = [f"synthetic_{i}" for i in range(200)]
    inventory = {
        "complete": False,
        "excluded_ids": ids[:100],
        "approvals": {"rija": "fixture", "rayyan": "fixture"},
    }
    with pytest.raises(PermissionError):
        choose_ids(ids, inventory, 48)
    inventory["complete"] = True
    selected = choose_ids(ids, inventory, 48)
    assert len(selected) == 48 and not set(selected).intersection(ids[:100])
    assert selected == choose_ids(list(reversed(ids)), inventory, 48)
    inventory["excluded_ids"] = ids[:160]
    with pytest.raises(ValueError, match="insufficient"):
        choose_ids(ids, inventory, 48)


def test_canonical_partial_records_preserved_on_failure():
    from tinymath.eval.canonical_hf import collect

    persisted = []

    def factory(request):
        generate = _canonical_factory(request)
        calls = 0

        def batch(items):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("synthetic failure")
            return generate(items)

        return batch

    with pytest.raises(RuntimeError):
        collect(_canonical_packet(), factory, lambda _: None, persisted.append)
    assert len(persisted) == 4


def test_real_hf_adapter_with_cpu_fixtures_captures_padding_eos_and_resolved_dispatch(monkeypatch):
    from pathlib import Path

    from tinymath.eval.canonical_hf import make_hf

    class Tensor:
        def __init__(self, values):
            self.values = values

        def tolist(self):
            return list(self.values)

        def __getitem__(self, key):
            return Tensor(self.values[key])

    class Inputs(dict):
        def to(self, device):
            return self

    class Matrix:
        def __init__(self, values):
            self.values = [Tensor(v) for v in values]
            self.shape = (len(values), len(values[0]))

        def __iter__(self):
            return iter(self.values)

    class Tokenizer:
        eos_token_id = 2
        pad_token_id = 2

        def encode(self, text, **kwargs):
            return [10, 11] if text == "short" else [10, 11, 12]

        def __call__(self, texts, **kwargs):
            ids = [self.encode(t) for t in texts]
            width = max(map(len, ids))
            return Inputs(
                input_ids=Matrix([[2] * (width - len(i)) + i for i in ids]),
                attention_mask=Matrix([[0] * (width - len(i)) + [1] * len(i) for i in ids]),
            )

        def decode(self, ids, **kwargs):
            return "The final answer is 42"

    class Config:
        def __init__(self, **kwargs):
            self.values = kwargs

        def to_dict(self):
            return dict(self.values)

    DynamicCache = type("DynamicCache", (), {"__module__": "transformers.cache_utils"})

    class Model:
        dtype = "torch.float16"
        device = "cuda:0"
        config = SimpleNamespace(_attn_implementation="eager")

        def eval(self):
            return self

        def parameters(self):
            return [SimpleNamespace(dtype="torch.float16")]

        def generate(self, **kwargs):
            return type(self)._sample(
                self,
                kwargs["input_ids"],
                generation_config=kwargs["generation_config"],
                logits_processor=[],
                stopping_criteria=[SimpleNamespace(eos_token_id=[2])],
                use_cache=True,
                past_key_values=DynamicCache(),
            )

        def _sample(
            self, input_ids, *, generation_config, logits_processor, stopping_criteria, use_cache,
            past_key_values
        ):
            return [Tensor(t.tolist() + [42, 2, 2]) for t in input_ids]

    torch = ModuleType("torch")
    torch.cuda = SimpleNamespace(
        is_available=lambda: True,
        get_device_name=lambda _: "Tesla T4",
        get_device_capability=lambda _: (7, 5),
    )
    torch.version = SimpleNamespace(cuda="13.0")
    torch.float16 = "torch.float16"
    torch.backends = SimpleNamespace(
        cuda=SimpleNamespace(matmul=SimpleNamespace(allow_tf32=False)),
        cudnn=SimpleNamespace(benchmark=False),
    )
    torch.are_deterministic_algorithms_enabled = lambda: False
    torch.use_deterministic_algorithms = lambda value: None
    torch.inference_mode = contextlib.nullcontext
    transformers = ModuleType("transformers")
    transformers.AutoTokenizer = SimpleNamespace(from_pretrained=Mock(return_value=Tokenizer()))
    transformers.AutoModelForCausalLM = SimpleNamespace(from_pretrained=Mock(return_value=Model()))
    transformers.GenerationConfig = Config
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    monkeypatch.setattr(
        "tinymath.eval.canonical_hf.subprocess.check_output", lambda *a, **k: "fixture-driver"
    )
    runtime = []
    adapter = make_hf(
        _canonical_packet(), Path("fixture-model"), Path("fixture-tokenizer"), runtime.append
    )
    rows = adapter(
        [
            {"prompt": "short", "input_token_ids": [10, 11]},
            {"prompt": "long", "input_token_ids": [10, 11, 12]},
        ]
    )
    assert rows[0]["input_token_ids"] == [10, 11] and rows[0]["left_pad_count"] == 1
    assert rows[0]["attention_mask"] == [0, 1, 1]
    assert rows[0]["generated_token_ids"] == [42, 2] and rows[0]["n_output_tokens"] == 2
    assert rows[0]["finish_reason"] == "stop"
    assert rows[0]["effective_generation"]["generation_config"]["cache_implementation"] == "dynamic"
    assert runtime[0]["attention"] == "eager"
    transformers.AutoModelForCausalLM.from_pretrained.assert_called_once()


def test_canonical_saved_schedule_verification_rejects_reordering():
    from tinymath.eval.canonical_hf import collect, verify_transcript

    request = _canonical_packet()
    rows, _ = collect(request, _canonical_factory, lambda _: None)
    verify_transcript(request, rows)
    rows[0], rows[1] = rows[1], rows[0]
    with pytest.raises(ValueError, match="schedule"):
        verify_transcript(request, rows)


def test_canonical_reference_metrics_measure_weak_model_without_performance_floor():
    from tinymath.eval.canonical_hf import collect
    from tinymath.eval.hf_recovery import reference_metrics

    request = _canonical_packet("replay")
    rows, _ = collect(request, _canonical_factory, lambda _: None)
    metrics = reference_metrics(rows, {item["id"]: "42" for item in request["items"]})
    assert metrics["reference_original"]["accuracy"] == 0
    assert metrics["reference_original"]["numeric_format_failures"] == 100
    assert metrics["reference_experimental"]["valid_numeric"] == 0


def test_canonical_preparer_binds_sample_without_circular_request_hash():
    from tinymath.eval.canonical_hf import digest
    from tinymath.eval.hf_prepare import build_request, sample_manifest

    class Native:
        def encode(self, text, *, add_special_tokens):
            assert not add_special_tokens
            return list(text.encode())

        def apply_chat_template(self, messages, *, add_generation_prompt, tokenize):
            text = "|".join(m["content"] for m in messages) + "|assistant"
            return self.encode(text, add_special_tokens=False) if tokenize else text

    ids = [f"synthetic_{i}" for i in range(48)]
    bindings = {"exclusion_inventory_sha256": "fixture-inventory", "sample_manifest_sha256": None}
    request = build_request(
        "pilot", ids, {i: "Synthetic question?" for i in ids}, Native(), bindings
    )
    assert request["bindings"]["sample_manifest_sha256"] == digest(
        sample_manifest("pilot", ids, "fixture-inventory")
    )
    assert bindings["sample_manifest_sha256"] is None
    assert "gold_answer" not in str(request)
    with pytest.raises(ValueError, match="sample hash"):
        build_request(
            "pilot",
            ids,
            {i: "Synthetic question?" for i in ids},
            Native(),
            {**bindings, "sample_manifest_sha256": "wrong"},
        )


def test_canonical_analysis_refuses_to_relabel_changed_scorer_as_original(tmp_path, monkeypatch):
    from tinymath.eval import hf_recovery
    from tinymath.eval.canonical_hf import digest, file_hash

    request = _canonical_packet()
    request["bindings"] = {"source_files": {"src/tinymath/eval/scorer.py": "wrong-version"}}
    request_file = tmp_path / "request.json"
    request_file.write_text(json.dumps(request))
    run = tmp_path / "run"
    run.mkdir()
    (run / "predictions.jsonl").write_text("")
    (run / "receipt.json").write_text(
        json.dumps(
            {
                "request_sha256": digest(request),
                "predictions_sha256": file_hash(run / "predictions.jsonl"),
                "status": "COMPLETE_NOT_GATE_ACCEPTANCE",
                "runtime": [{"synthetic": True}],
                "bindings": request["bindings"],
            }
        )
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "analysis",
            "--request",
            str(request_file),
            "--run",
            str(run),
            "--out",
            str(tmp_path / "out.json"),
        ],
    )
    with pytest.raises(ValueError, match="frozen scorer"):
        hf_recovery.main()
    assert not (tmp_path / "out.json").exists()


@pytest.mark.parametrize("damage", ["missing", "zero", "nonbinary", "dimension", "right", "pad"])
def test_canonical_masks_fail_closed_in_transcript_and_replay(damage):
    from tinymath.eval.canonical_hf import collect, replay_analysis, verify_transcript

    request = _canonical_packet("replay")
    rows, _ = collect(request, _canonical_factory, lambda _: None)
    row = rows[100]
    if damage == "missing":
        del row["attention_mask"]
    elif damage == "zero":
        row["attention_mask"] = [0, 0]
    elif damage == "nonbinary":
        row["attention_mask"] = [1, 2]
    elif damage == "dimension":
        row["attention_mask"] = [[1, 1]]
    elif damage == "right":
        row["attention_mask"] = [1, 0]
    else:
        row["left_pad_count"] = 1
    for check in (lambda: verify_transcript(request, rows), lambda: replay_analysis(rows)):
        with pytest.raises(ValueError, match="mask"):
            check()


def test_canonical_valid_variable_length_left_padded_batches_pass():
    from tinymath.eval.canonical_hf import collect, replay_analysis, verify_transcript

    request = _canonical_packet("replay")
    request["items"][0]["selected"]["input_token_ids"] = [10]

    def factory(req):
        base = _canonical_factory(req)

        def generate(items):
            rows = base(items)
            width = max(len(i["input_token_ids"]) for i in items)
            for row in rows:
                n = len(row["input_token_ids"])
                row["left_pad_count"] = width - n
                row["attention_mask"] = [0] * (width - n) + [1] * n
            return rows

        return generate

    rows, _ = collect(request, factory, lambda _: None)
    verify_transcript(request, rows)
    assert rows[0]["attention_mask"] == [0, 1]
    assert replay_analysis(rows)["fixed_condition_replay_passed"]


def test_pilot_secondary_correctness_harm_prevents_adoption_recommendation():
    from tinymath.eval.hf_recovery import pilot_analysis

    gold = {str(i): str(i + 100) for i in range(48)}
    rows = [
        {
            "id": i,
            "variant": variant,
            "raw_output": text,
            "finish_reason": "stop",
            "n_output_tokens": 5,
        }
        for i in gold
        for variant, text in (
            ("control", f"Answer: {gold[i]}"),
            ("candidate", f"The final answer is {int(gold[i]) + 100}"),
        )
    ]
    result = pilot_analysis(rows, gold, human_quality_passed=True)
    assert result["paired_contrasts"]["correct"]["prompt_effect_original_scorer"]["difference"] == 0
    assert result["paired_contrasts"]["correct"]["prompt_effect_experimental_scorer"]["ci95"] == [
        -1,
        -1,
    ]
    assert result["outcome"] == "SECONDARY_CORRECTNESS_HARM_STOP_FOR_REVIEW"
    assert result["secondary_correctness_harm"] and not result["noninferiority_demonstrated"]


def test_gate_v2_rejects_proposed_fixture_and_preserves_exact_prompt_versions():
    from tinymath.eval.gate_a_v2 import validate_policy

    cfg = load_yaml(evaluator.ROOT / "configs/eval/canonical_hf_v1.yaml")
    # Retain the inactive-policy regression after genuine D21 adoption.
    cfg["status"] = "PROPOSED_NOT_ACTIVE"
    validate_policy(cfg)
    with pytest.raises(PermissionError):
        validate_policy(cfg, require_active=True)
    cfg["templates"]["natural-language-r3"] += " Changed."
    with pytest.raises(ValueError, match="prompt"):
        validate_policy(cfg)


def test_gate_v2_extraction_applicability_is_bound_to_qualification():
    from tinymath.eval.canonical_hf import digest, file_hash
    from tinymath.eval.gate_a_v2 import extraction_applicable
    from tinymath.eval.scoring_policy import EXPERIMENTAL, ROOT

    request = _canonical_packet("replay")
    request["bindings"]["criteria_sha256"] = "frozen-criteria"
    evidence = {
        "review_evidence_qualifies": True,
        "confirmation_request_sha256": digest(request),
        "confirmation_receipt_sha256": "receipt",
        "criteria_sha256": "frozen-criteria",
        "extractor_sha256": file_hash(ROOT / "src/tinymath/eval/experimental_extraction.py"),
    }
    cfg = {"scorer_version": EXPERIMENTAL}
    assert extraction_applicable(cfg, evidence, request, "receipt")
    assert not extraction_applicable(cfg, evidence, request, "other-receipt")
    assert not extraction_applicable(cfg, {}, request, "receipt")


@pytest.mark.parametrize("cache_capture", [
    {"use_cache": True, "cache_class": "transformers.cache_utils.DynamicCache"},
    {},
    {"use_cache": False, "cache_class": "builtins.NoneType"},
    {"use_cache": True, "cache_class": "transformers.cache_utils.StaticCache"},
    {"use_cache": True},
    {"cache_class": "transformers.cache_utils.DynamicCache"},
    {"use_cache": False, "cache_class": "transformers.cache_utils.DynamicCache"},
    {"use_cache": 1, "cache_class": "transformers.cache_utils.DynamicCache"},
    {"use_cache": True, "cache_class": None},
])
def test_gate_v2_rejects_runtime_receipt_mismatch_before_native_model_access(
    tmp_path, cache_capture
):
    import importlib.metadata

    from tinymath.eval.canonical_hf import SETTINGS, digest, file_hash
    from tinymath.eval.gate_a_v2 import bound_run
    from tinymath.eval.scoring_policy import ROOT, SCORING_SOURCES

    request = _canonical_packet("replay")
    request["bindings"] = {
        "source_files": {p: file_hash(ROOT / p) for p in SCORING_SOURCES},
        "scoring_versions": {
            p: importlib.metadata.version(p) for p in ("math-verify", "sympy", "numpy")
        },
        "source_commit": "synthetic",
        "driver_version": "synthetic-driver",
    }
    path = tmp_path / "predictions.jsonl"
    path.write_text("")
    receipt = {
        "status": "COMPLETE_NOT_GATE_ACCEPTANCE",
        "request_sha256": digest(request),
        "source_commit": "synthetic",
        "bindings": request["bindings"],
        "predictions_sha256": file_hash(path),
        "versions": {p: SETTINGS[p] for p in ("torch", "transformers", "tokenizers", "numpy")},
        "runtime": [{"gpu_name": "different-GPU"}],
    }
    with pytest.raises(ValueError, match="runtime"):
        bound_run(request, receipt, path)
    from tinymath.eval.canonical_hf import collect

    rows, _ = collect(request, _canonical_factory, lambda _: None)
    resolved = {
        "do_sample": False,
        "num_beams": 1,
        "num_return_sequences": 1,
        "max_new_tokens": 512,
        "min_new_tokens": 0,
        "eos_token_id": 2,
        "pad_token_id": 2,
        "use_cache": True,
        "cache_implementation": "dynamic",
        "disable_compile": True,
        "repetition_penalty": 1.0,
        "no_repeat_ngram_size": 0,
        "forced_eos_token_id": None,
        "forced_bos_token_id": None,
        "suppress_tokens": None,
        "begin_suppress_tokens": None,
        "stop_strings": None,
    }
    for row in rows:
        row["effective_generation"] = {
            "generation_config": resolved,
            "logits_processor": [],
            "stopping_criteria": [],
            "model_kwargs": cache_capture,
        }
        row["effective_generation_sha256"] = digest(row["effective_generation"])
    path.write_text("\n".join(json.dumps(r) for r in rows))
    receipt["predictions_sha256"] = file_hash(path)
    receipt["runtime"] = [
        {
            "gpu_name": "Tesla T4",
            "gpu_capability": [7, 5],
            "cuda": SETTINGS["cuda"],
            "python": SETTINGS["python"],
            "dtype": "torch.float16",
            "attention": "eager",
            "padding_side": "left",
            "pad_token_id": 2,
            "tokenizer_eos_token_id": 2,
            "driver_version": "synthetic-driver",
            "tf32_matmul": False,
            "cudnn_benchmark": False,
            "deterministic_algorithms": False,
            "model_class": "synthetic.Model",
            "parameter_dtype_counts": {"torch.float16": 1},
        }
    ]
    from tinymath.eval.canonical_hf import replay_analysis, verify_transcript

    valid_cache = (
        cache_capture.get("use_cache") is True
        and cache_capture.get("cache_class") == "transformers.cache_utils.DynamicCache"
    )
    if not valid_cache:
        # Rehash every modified record and receipt: binding consistency alone
        # must never make missing/contradictory observed cache evidence valid.
        for check in (lambda: bound_run(request, receipt, path),
                      lambda: verify_transcript(request, rows),
                      lambda: replay_analysis(rows)):
            with pytest.raises(ValueError, match="cache"):
                check()
        return
    assert len(bound_run(request, receipt, path)) == 200
    assert replay_analysis(rows)["fixed_condition_replay_passed"]
    for row in rows:
        row["effective_generation"]["generation_config"]["do_sample"] = True
        row["effective_generation_sha256"] = digest(row["effective_generation"])
    path.write_text("\n".join(json.dumps(r) for r in rows))
    receipt["predictions_sha256"] = file_hash(path)
    with pytest.raises(ValueError, match="decoding"):
        bound_run(request, receipt, path)


def test_recovery_secondary_policy_requires_explicit_version_and_keeps_v2():
    from tinymath.eval.hf_recovery import secondary_extractor

    text = "Answer: 42\nSo the result is approximately 42."
    assert secondary_extractor("explicit-numeric-v2")(text).answer == "42"
    assert secondary_extractor("explicit-numeric-v3")(text).answer is None
    with pytest.raises(ValueError, match="frozen secondary"):
        secondary_extractor("latest")


def test_recovery_original_policy_replay_fallback_remains_analyzable():
    from tinymath.eval.hf_recovery import analysis_secondary_policy

    request = {"kind": "replay", "bindings": {"scorer_version": "legacy-v1"}}
    assert analysis_secondary_policy(request) == "explicit-numeric-v2"
    request = {"kind": "pilot", "bindings": {"scorer_version": "explicit-numeric-v3"}}
    assert analysis_secondary_policy(request) == "explicit-numeric-v3"
    with pytest.raises(ValueError):
        analysis_secondary_policy({"kind": "pilot", "bindings": {"scorer_version": "latest"}})


@pytest.mark.parametrize("class_name", ["DynamicCache", "StaticCache", None])
@pytest.mark.parametrize("use_cache", [True, False, None])
def test_cache_observer_records_actual_object_without_configured_default(class_name, use_cache):
    from tinymath.eval.canonical_hf import observe_decode, validate_cache_capture

    cache = (type(class_name, (), {"__module__": "transformers.cache_utils"})()
             if class_name is not None else None)
    config = SimpleNamespace(to_dict=lambda: {"use_cache": True, "cache_implementation": "dynamic"})
    events, forwarded = [], []

    class Model:
        def _sample(self, *, generation_config, logits_processor, stopping_criteria, **kwargs):
            forwarded.append(kwargs)
            return cache

    model = Model()
    with observe_decode(model, events.append):
        assert model._sample(generation_config=config, logits_processor=[], stopping_criteria=[],
                             use_cache=use_cache, past_key_values=cache) is cache
    assert forwarded[0]["past_key_values"] is cache
    assert forwarded[0]["use_cache"] is use_cache
    assert events[0]["model_kwargs"] == {
        "use_cache": use_cache,
        "cache_class": "transformers.cache_utils." + class_name if class_name else None,
    }
    if class_name == "DynamicCache" and use_cache is True:
        validate_cache_capture(events[0])
    else:
        with pytest.raises(ValueError, match="cache"):
            validate_cache_capture(events[0])


@pytest.mark.parametrize("cache_capture", [
    {}, {"use_cache": False, "cache_class": "builtins.NoneType"},
    {"use_cache": True, "cache_class": "transformers.cache_utils.StaticCache"},
])
def test_canonical_collection_rejects_invalid_observed_cache_before_persisting(cache_capture):
    from tinymath.eval.canonical_hf import collect

    def factory(request):
        generate = _canonical_factory(request)

        def damaged(items):
            records = generate(items)
            for row in records:
                row["effective_generation"]["model_kwargs"] = cache_capture
            return records
        return damaged

    persisted = []
    with pytest.raises(ValueError, match="cache"):
        collect(_canonical_packet(), factory, lambda _: None, persisted.append)
    assert persisted == []


@pytest.mark.parametrize("temperature", [.5, .7])
def test_native_d12_sampling_uses_per_question_rng_and_exact_settings(monkeypatch, temperature):
    torch = ModuleType('torch')
    torch.cuda = SimpleNamespace(is_available=lambda: True)
    torch.float16 = 'float16'
    torch.random = SimpleNamespace(fork_rng=Mock(side_effect=lambda **kw: contextlib.nullcontext()))
    torch.manual_seed = Mock()
    torch.inference_mode = contextlib.nullcontext
    transformers = ModuleType('transformers')
    model = Mock(device='cuda:0', generation_config=SimpleNamespace(eos_token_id=[99]))
    model.generate.return_value = np.array([[1, 2, 10, 99]])
    transformers.AutoModelForCausalLM = SimpleNamespace(from_pretrained=Mock(return_value=model))
    transformers.GenerationConfig = Mock(side_effect=lambda **kwargs: kwargs)
    monkeypatch.setitem(sys.modules, 'torch', torch)
    monkeypatch.setitem(sys.modules, 'transformers', transformers)

    class Batch(dict):
        def to(self, device):
            assert device == 'cuda:0'
            return self

    class BatchTokenizer(Tokenizer):
        def __call__(self, texts, **kwargs):
            assert kwargs == dict(padding=True, truncation=False,
                                  add_special_tokens=False, return_tensors='pt')
            return Batch(input_ids=np.array([[1, 2]]), attention_mask=np.array([[1, 1]]))
    tokenizer = BatchTokenizer()
    generate = generation.make_generator(
        config(), tokenizer, tokenizer_revision=config().revision, allow_sampling=True,
    )
    params = {"temperature": temperature, "top_p": .95, "max_new_tokens": 512,
              "stop": "eos", "seeds": [17, 23]}
    assert len(generate(['first', 'second'], params)) == 2
    assert [call.args[0] for call in torch.manual_seed.call_args_list] == [17, 23]
    assert torch.random.fork_rng.call_count == 2
    assert transformers.GenerationConfig.call_args.kwargs == dict(
        do_sample=True, num_beams=1, num_return_sequences=1, max_new_tokens=512,
        eos_token_id=[99], pad_token_id=None, temperature=temperature, top_p=.95,
    )
    with pytest.raises(ValueError, match="D12"):
        generate(['first'], {**params, "seeds": [17], "top_p": .8})


def test_agent_native_adapter_preserves_rendering_and_candidate_metadata(monkeypatch):
    from tinymath.agent.loop import Candidate

    native = Mock(return_value=[evaluator.GenResult("The final answer is 5", "stop", 9)])
    factory = Mock(return_value=native)
    monkeypatch.setattr(generation, "make_generator", factory)
    render = Mock(side_effect=lambda q: "accepted-render:" + q)
    generate = generation.make_agent_generator(
        config(), Tokenizer(), render, tokenizer_revision=config().revision,
    )
    params = {"temperature": .5, "top_p": .95, "max_new_tokens": 512,
              "stop": "eos", "seeds": [17]}
    assert generate(["Synthetic question?"], params) == [
        Candidate("The final answer is 5", "stop", 9),
    ]
    native.assert_called_once_with(["accepted-render:Synthetic question?"], params)
    assert factory.call_args.kwargs["allow_sampling"] is True


@pytest.fixture
def replay_controller_fixture(controller_fixture):
    """Synthetic 100-item replay with real official T2.11/HO04/HO06 checks."""
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    with (f.root / "tasks.yaml").open("a") as stream:
        stream.write(
            "  T2.11: {lead: rija, needs: [T2.10], handoffs_in: [HO-04, HO-06], "
            "decisions: [D20, D21]}\n"
        )
    (f.root / "state/tasks/T2.10.yaml").write_text("status: done\n")
    with (f.root / "DECISIONS.md").open("a") as stream:
        stream.write("| D21 | synthetic replay choice | fixture | DECIDED |\n")
    with (f.root / "handoffs/registry.yaml").open("a") as stream:
        stream.write(
            "  HO-04: {name: fixture, producer: rayyan, consumers: [rija], "
            "requires_ack: true}\n"
        )
    shutil.copyfile(f.root / "handoffs/HO-06.md", f.root / "handoffs/HO-04.md")
    f.git("add", ".")
    f.git("commit", "-qm", "synthetic replay dependencies")
    f.git("fetch", "-q", "origin")
    request = _canonical_packet("replay")
    request["bindings"] = {**f.request["bindings"],
                           "source_commit": f.git("rev-parse", "HEAD"),
                           "sample_manifest_sha256": "c" * 64}
    receipt = hp.controller_preflight(request, "synthetic-replay-01", root=f.root)
    return SimpleNamespace(root=f.root, request=request, receipt=receipt, git=f.git)


def test_replay_controller_uses_official_task_and_both_handoffs(replay_controller_fixture):
    from tinymath.eval import hf_prepare as hp

    f = replay_controller_fixture
    hp.validate_controller_preflight(f.request, f.receipt, root=f.root)
    assert f.receipt["task"] == "T2.11"
    assert [(r["script"], r["arguments"]) for r in f.receipt["evidence"]["checks"]] == [
        ("check_ready.py", ["T2.11"]), ("handoff.py", ["verify", "HO-04"]),
        ("handoff.py", ["verify", "HO-06"])]
    assert f.receipt["evidence"]["HO04_record_sha256"] == sha256_file(f.root / "handoffs/HO-04.md")
    assert len(f.request["items"]) == 100


@pytest.mark.parametrize(
    "damage", ["task", "missing_ho04_binding", "ho04_binding", "missing_ho04_check"]
)
def test_replay_controller_rejects_cross_task_or_incomplete_receipts(
    replay_controller_fixture, damage,
):
    from tinymath.eval import hf_prepare as hp

    f = replay_controller_fixture
    receipt = json.loads(json.dumps(f.receipt))
    if damage == "task":
        receipt["task"] = "T2.10"
    elif damage == "missing_ho04_binding":
        del receipt["evidence"]["HO04_record_sha256"]
    elif damage == "ho04_binding":
        receipt["evidence"]["HO04_record_sha256"] = "0" * 64
    else:
        del receipt["evidence"]["checks"][1]
    with pytest.raises(ValueError):
        hp.validate_controller_receipt_bindings(f.request, receipt)


@pytest.mark.parametrize("damage", ["ho04_missing", "ho04_artifact", "d21_tbd", "pilot_partial"])
def test_replay_controller_official_dependencies_fail_closed(replay_controller_fixture, damage):
    import subprocess

    from tinymath.eval import hf_prepare as hp

    f = replay_controller_fixture
    if damage == "ho04_missing":
        (f.root / "handoffs/HO-04.md").unlink()
    elif damage == "ho04_artifact":
        p = f.root / "handoffs/HO-04.md"
        p.write_text(p.read_text().replace("sha256:", "sha256: invalid #"))
    elif damage == "d21_tbd":
        p = f.root / "DECISIONS.md"
        p.write_text(p.read_text().replace("| D21 | synthetic replay choice | fixture | DECIDED |",
                                          "| D21 | synthetic replay choice | fixture | TBD |"))
    else:
        (f.root / "state/tasks/T2.10.yaml").write_text("status: partial\n")
    f.git("add", ".")
    f.git("commit", "-qm", "synthetic missing replay prerequisite")
    f.git("fetch", "-q", "origin")
    f.request["bindings"]["source_commit"] = f.git("rev-parse", "HEAD")
    with pytest.raises(subprocess.CalledProcessError):
        hp.controller_preflight(f.request, "synthetic-replay-02", root=f.root)


def test_pilot_controller_receipt_schema_remains_unchanged(controller_fixture):
    from tinymath.eval import hf_prepare as hp

    f = controller_fixture
    hp.validate_controller_receipt_bindings(f.request, f.receipt)
    assert f.receipt["task"] == "T2.10"
    assert "HO04_record_sha256" not in f.receipt["evidence"]
    f.receipt["task"] = "T2.11"
    with pytest.raises(ValueError):
        hp.validate_controller_receipt_bindings(f.request, f.receipt)


def test_gate_v2_adopted_policy_declares_the_already_qualified_selection():
    from tinymath.eval.gate_a_v2 import validate_policy

    cfg = load_yaml(evaluator.ROOT / "configs/eval/canonical_hf_v1.yaml")
    validate_policy(cfg, require_active=True)
    assert cfg["prompt_version"] == "natural-language-r3"
    assert cfg["scorer_version"] == "legacy-v1"
    assert cfg["new_grammar_review"] == "no_new_grammar"
# T2.8 canonical baseline preparation. All records below are synthetic.


def _baseline_packet():
    # Hash actual strings, not numerical gold; no dataset is opened.
    import hashlib

    from tinymath.eval import baselines as b
    from tinymath.eval.canonical_hf import REVISION, SETTINGS

    return {"protocol": b.PROTOCOL, "kind": "baseline", "revision": REVISION,
            "settings": dict(SETTINGS), "limits": dict(b.LIMITS), "arms": b.ARMS.copy(),
            "bindings": {}, "items": [
                {"id": f"synthetic-{n}", **{
                    arm: {"prompt": f"{arm}:{n}",
                          "prompt_sha256": hashlib.sha256(f"{arm}:{n}".encode()).hexdigest(),
                          "input_token_ids": [1, 42]}
                    for arm in b.ARMS}}
                for n in range(500)]}


def _baseline_factory(request):
    def generate(items):
        width = max(len(p["input_token_ids"]) for p in items)
        result = _canonical_factory(request)(items)
        for packet, row in zip(items, result):
            padding = width - len(packet["input_token_ids"])
            row["attention_mask"] = [0] * padding + [1] * len(packet["input_token_ids"])
            row["left_pad_count"] = padding
            row["effective_generation"] = {
                "generation_config": {
                    "do_sample": False, "num_beams": 1, "num_return_sequences": 1,
                    "max_new_tokens": 512, "min_new_tokens": 0, "eos_token_id": 2,
                    "pad_token_id": 2, "use_cache": True, "cache_implementation": "dynamic",
                    "disable_compile": True, "repetition_penalty": 1.0,
                    "no_repeat_ngram_size": 0, "forced_eos_token_id": None,
                    "forced_bos_token_id": None, "suppress_tokens": None,
                    "begin_suppress_tokens": None, "stop_strings": None,
                }, "logits_processor": [], "stopping_criteria": [],
                "model_kwargs": {"use_cache": True,
                                 "cache_class": "transformers.cache_utils.DynamicCache"},
            }
        return result
    return generate


def test_baseline_fixed_schedule_model_count_actual_padding_and_weak_model_measurable():
    from tinymath.eval import baselines as b

    packet = _baseline_packet()
    packet["items"][0]["V0_zero_A"]["input_token_ids"].append(43)
    factory = Mock(side_effect=_baseline_factory)
    seeds = []
    rows, receipt = b.collect(packet, factory, seeds.append)
    factory.assert_called_once_with(packet)
    assert len(rows) == 2400 and receipt["calls"] == 600
    assert receipt["model_constructions"] == 1 and seeds == [0] * 601
    assert rows[1]["left_pad_count"] == 1 and rows[1]["attention_mask"] == [0, 1, 1]
    assert b.verify_rows(packet, rows) == {a: {"n": 100, "exact_tokens": 100} for a in b.ARMS}
    for arm in b.ARMS:
        assert sum(r["arm"] == arm and r["variant"] == "reference" for r in rows) == 500
        assert sum(r["arm"] == arm and r["variant"] == "replay" for r in rows) == 100


@pytest.mark.parametrize("change", ["gold", "duplicate", "hash", "boolean_token",
                                         "batch", "bool_seed", "limit", "extra_arm"])
def test_baseline_request_tamper_fails_before_factory(change):
    from tinymath.eval import baselines as b

    request = _baseline_packet()
    if change == "gold":
        request["items"][0]["gold"] = "forbidden"
    elif change == "duplicate":
        request["items"][0]["id"] = request["items"][1]["id"]
    elif change == "hash":
        request["items"][0]["V0_zero_A"]["prompt"] += "changed"
    elif change == "boolean_token":
        request["items"][0]["V0_zero_A"]["input_token_ids"] = [True]
    elif change == "batch":
        request["settings"]["batch_size"] = 8
    elif change == "bool_seed":
        request["settings"]["seed"] = False
    elif change == "limit":
        request["limits"]["worker_seconds"] += 1
    else:
        request["arms"]["other"] = {}
    factory = Mock()
    with pytest.raises(ValueError):
        b.collect(request, factory, lambda _: None)
    factory.assert_not_called()


@pytest.mark.parametrize("fault", ["cache_missing", "static_cache", "disabled_cache",
                                        "sampling", "bool_beams", "bad_eos", "bad_mask"])
def test_baseline_invalid_observed_capture_rejected_on_first_call(fault):
    from tinymath.eval import baselines as b

    request = _baseline_packet()
    calls = []

    def factory(r):
        def generate(items):
            calls.append(1)
            result = _baseline_factory(r)(items)
            row = result[0]
            effective = row["effective_generation"]
            if fault == "cache_missing":
                del effective["model_kwargs"]
            elif fault == "static_cache":
                effective["model_kwargs"]["cache_class"] = "transformers.cache_utils.StaticCache"
            elif fault == "disabled_cache":
                effective["model_kwargs"]["use_cache"] = False
            elif fault == "sampling":
                effective["generation_config"]["do_sample"] = True
            elif fault == "bool_beams":
                effective["generation_config"]["num_beams"] = True
            elif fault == "bad_eos":
                row["generated_token_ids"] = [42, 43]
            else:
                row["attention_mask"] = [0, 1]
            return result
        return generate

    with pytest.raises(ValueError):
        b.collect(request, factory, lambda _: None)
    assert calls == [1]


def test_baseline_replay_divergence_stops_after_first200_preserving_partial(tmp_path):
    from tinymath.eval import baselines as b

    request = _baseline_packet()
    calls = []

    def factory(r):
        def generate(items):
            calls.append(1)
            result = _baseline_factory(r)(items)
            if len(calls) == 26:
                result[0]["generated_token_ids"] = [43, 2]
            return result
        return generate

    out = tmp_path / "synthetic"
    with pytest.raises(ValueError, match="100/100 replay failed"):
        b.collect_fixture_evidence(request, factory, out, lambda _: None)
    assert len(calls) == 50
    assert len(list(read_jsonl(out / "predictions.jsonl"))) == 200
    assert json.loads((out / "receipt.json").read_text())["n_saved"] == 200
    old = (out / "predictions.jsonl").read_bytes()
    with pytest.raises(FileExistsError):
        b.collect_fixture_evidence(request, Mock(), out, lambda _: None)
    assert (out / "predictions.jsonl").read_bytes() == old


def test_baseline_deadline_counts_factory_and_last_call_time():
    from tinymath.eval import baselines as b

    factory = Mock(side_effect=_baseline_factory)
    times = iter([0, 0, b.LIMITS["worker_seconds"]])
    with pytest.raises(TimeoutError):
        b.collect(_baseline_packet(), factory, lambda _: None, clock=lambda: next(times))
    factory.assert_called_once()


def test_baseline_analysis_does_not_double_count_replay_or_select_v1_or_decide_d19(
    tmp_path, monkeypatch,
):
    from tinymath.eval import baselines as b

    packet = _baseline_packet()
    rows, _ = b.collect(packet, _baseline_factory, lambda _: None)
    for row in rows:
        row["raw_output"] = "V1 correct" if row["arm"] == "V1_A" else "unreadable"
    # Test aggregation independently of the unchanged scorer's own regression suite.
    monkeypatch.setattr(b, "score_with_policy", lambda text, gold, finish, policy:
                        SimpleNamespace(correct=text == "V1 correct", format_failure=True,
                                        truncated=False))
    report = b.summarize(packet, rows, {i["id"]: "synthetic" for i in packet["items"]})
    assert report["metrics"]["V1_A"]["correct"] == 500
    assert report["metrics"]["V0_zero_A"]["n"] == 500
    assert report["reference_outputs"] == 2000
    assert report["replay_outputs_excluded_from_accuracy"] == 400
    assert report["V0_reference"] == "V0_zero_A" and report["V0_tie"]
    assert report["secondary_best_of_three"] == "V1_A"
    assert report["system_B_minus_A"]["ci95"] == (0.0, 0.0)
    assert not report["D19_decided"]
    assert all(not s["used_for_selection"] for s in report["descriptive_secondary"].values())
    b.write_tables(report, tmp_path / "tables")
    assert (tmp_path / "tables/baselines_val.md").exists()
    with pytest.raises(ValueError, match="never overwrite"):
        b.write_tables(report, tmp_path / "tables")
    with pytest.raises(ValueError, match="complete2400"):
        b.verify_rows(packet, rows[:-1])


def test_baseline_preparation_fresh_prefix_and_train_only_five_shot():
    from tinymath.eval import baselines as b

    class NativeFixture(Tokenizer):
        def encode(self, text, add_special_tokens):
            assert add_special_tokens is False
            return [1, len(text)]

    validation = [{"id": f"synthetic-{n}", "question": "A synthetic math question?"}
                  for n in range(500)]
    examples = [{"id": f"train-{n}", "question": f"Training example {n}?",
                 "solution": "TRAINING SOLUTION ONLY"} for n in range(5)]
    inventory = {"complete": True, "approvals": {"rija": "genuine", "rayyan": "genuine"},
                 "excluded_ids": [i["id"] for i in validation[:248]]}
    request = b.prepare_request(validation, examples, inventory, NativeFixture(), {})
    assert not set(i["id"] for i in request["items"][:100]) & set(inventory["excluded_ids"])
    assert len(b.schedule(request)) == 600
    five = request["items"][0]["V0_five_A"]["prompt"]
    assert five.count("TRAINING SOLUTION ONLY") == 5
    assert "TRAINING SOLUTION ONLY" not in request["items"][0]["V0_zero_A"]["prompt"]
    inventory["complete"] = False
    with pytest.raises(PermissionError):
        b.prepare_request(validation, examples, inventory, NativeFixture(), {})


@pytest.mark.parametrize("reason", ["wrong_owner", "skip_fetch", "stale", "blocked"])
def test_baseline_real_prepare_refuses_before_opening_data_or_tokenizer(
    tmp_path, monkeypatch, reason,
):
    import subprocess

    from tinymath.eval import baseline_prepare as p

    monkeypatch.setenv("TINYMATH_LEAD", "rayyan" if reason == "wrong_owner" else "rija")
    monkeypatch.delenv("TINYMATH_SKIP_FETCH", raising=False)
    if reason == "skip_fetch":
        monkeypatch.setenv("TINYMATH_SKIP_FETCH", "1")
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if reason == "stale" or (reason == "blocked" and "T2.8" in command):
            raise subprocess.CalledProcessError(11 if reason == "stale" else 10, command)
        return SimpleNamespace(returncode=0, stdout="verified")

    monkeypatch.setattr(p.subprocess, "run", run)
    missing = tmp_path / "must-never-be-opened"
    with pytest.raises((PermissionError, subprocess.CalledProcessError)):
        p.prepare(missing, missing, missing, tmp_path / "out")
    assert not (tmp_path / "out").exists()
    if reason in {"wrong_owner", "skip_fetch"}:
        assert not calls


def _baseline_authorized_records():
    """Invented approvals ONLY for synthetic contract tests; never execution evidence."""
    from tinymath.eval import baseline_prepare as p
    from tinymath.eval import baseline_runtime as r
    from tinymath.eval import hf_prepare as hp

    request = _baseline_packet()
    request["bindings"] = {k: "a" * 64 for k in r.BINDINGS}
    request["bindings"].update(
        source_commit="b" * 40, source_files={s: "a" * 64 for s in p.SOURCES},
        snapshot_files={s: "a" * 64 for s in p.SNAPSHOT_FILES},
        scoring_versions={s: "synthetic" for s in ("math-verify", "sympy", "numpy")},
        driver_version="synthetic-driver",
        runtime_environment={"CUDA_VISIBLE_DEVICES": "0", "PYTHONHASHSEED": None,
                             "CUBLAS_WORKSPACE_CONFIG": None, "CUDA_LAUNCH_BLOCKING": None,
                             "NVIDIA_TF32_OVERRIDE": None})
    preflight = {"boundary": hp.CONTROLLER_BOUNDARY, "task": "T2.8",
                 "run_id": "SYNTHETIC-baseline-test", "request_sha256": hp.digest(request),
                 "evidence": {"source_commit": "b" * 40, "development_tree_dirty": False,
                              "checks": [{"script": s, "arguments": a, "returncode": 0,
                                          "stdout_sha256": "c" * 64} for s, a in r.CHECKS]},
                 "coordination": {"synthetic_fixture": True}}
    common = {"controller_boundary": hp.CONTROLLER_BOUNDARY,
              "controller_preflight_sha256": hp.digest(preflight), "run_id": preflight["run_id"],
              "request_sha256": hp.digest(request)}
    freeze = {**common, "status": "FROZEN", "approvals": {}, "resource_review": {
        "approved": True, "actual_accounting_confirmed": True,
        "whole_chain_plan_sha256": "d" * 64, "available_quota_seconds": 100000,
        "remaining_chain_reservation_seconds": 49200, "charged_multiplier": 2}}
    launch = {**common, "stage": "LAUNCH"}
    for stage, record in [("FREEZE", freeze), ("LAUNCH", launch)]:
        if stage == "LAUNCH":
            record["freeze_sha256"] = hp.digest(freeze)
        subject = (hp.freeze_authorization_subject(freeze)
                   if stage == "FREEZE" else hp.digest(freeze))
        record["approvals"] = {h: f"SYNTHETIC-TEST-{stage}-{h}" for h in ("rija", "rayyan")}
        record["human_authorizations"] = {
            h: {"human": h, "stage": stage, "subject_sha256": subject,
                "reference": record["approvals"][h],
                "record_sha256": hp.digest({"SYNTHETIC-TEST": h, "stage": stage})}
            for h in ("rija", "rayyan")}
    submission = {"boundary": hp.CONTROLLER_BOUNDARY, "run_id": preflight["run_id"],
                  "request_sha256": hp.digest(request), "preflight_sha256": hp.digest(preflight),
                  "freeze_sha256": hp.digest(freeze), "launch_sha256": hp.digest(launch),
                  "issued_at": 1000, "submit_before": 1300, "worker_start_before": 87400}
    return {"request": request, "preflight": preflight, "freeze": freeze,
            "launch": launch, "submission": submission}


def _baseline_payload(tmp_path, records):
    out = tmp_path / "payload"
    out.mkdir()
    for name, record in records.items():
        (out / (name + ".json")).write_text(json.dumps(record))
    return out


@pytest.mark.parametrize("damage", ["none", "task", "missing_launch", "reused_stage",
                                         "small_budget", "extra_gold", "hash", "dirty"])
def test_baseline_controller_approvals_bind_actual_task_stage_resources_and_source(damage):
    from tinymath.eval import baseline_runtime as r

    records = _baseline_authorized_records()
    if damage == "task":
        records["preflight"]["task"] = "T2.11"
    elif damage == "missing_launch":
        records["launch"]["human_authorizations"].pop("rija")
    elif damage == "reused_stage":
        records["launch"]["human_authorizations"] = records["freeze"]["human_authorizations"]
    elif damage == "small_budget":
        records["freeze"]["resource_review"]["remaining_chain_reservation_seconds"] = 41000
        # Rebind the explicitly synthetic authorizations so this reaches the
        # resource check, rather than merely rejecting an altered subject hash.
        from tinymath.eval import hf_prepare as hp

        for evidence in records["freeze"]["human_authorizations"].values():
            evidence["subject_sha256"] = hp.freeze_authorization_subject(records["freeze"])
        records["launch"]["freeze_sha256"] = hp.digest(records["freeze"])
        for evidence in records["launch"]["human_authorizations"].values():
            evidence["subject_sha256"] = hp.digest(records["freeze"])
    elif damage == "extra_gold":
        records["launch"]["gold"] = "forbidden"
    elif damage == "hash":
        records["launch"]["controller_preflight_sha256"] = "e" * 64
    elif damage == "dirty":
        records["preflight"]["evidence"]["development_tree_dirty"] = True
    args = [records[n] for n in ("request", "preflight", "freeze", "launch")]
    if damage == "none":
        r.validate_approvals(*args)
    elif damage == "small_budget":
        with pytest.raises(PermissionError, match="provider cap"):
            r.validate_approvals(*args)
    else:
        with pytest.raises((ValueError, PermissionError)):
            r.validate_approvals(*args)


@pytest.mark.parametrize("damage", ["extra_file", "duplicate_json", "symlink", "missing_file"])
def test_baseline_payload_rejects_hidden_data_before_model_construction(
    tmp_path, monkeypatch, damage,
):
    from tinymath.eval import baseline_runtime as r

    records = _baseline_authorized_records()
    payload = _baseline_payload(tmp_path, records)
    if damage == "extra_file":
        (payload / "gsm8k_val.jsonl").write_text("SYNTHETIC forbidden gold")
    elif damage == "duplicate_json":
        (payload / "request.json").write_text('{"kind":"baseline","kind":"baseline"}')
    elif damage == "symlink":
        (payload / "request.json").unlink()
        (payload / "request.json").symlink_to(tmp_path / "missing")
    else:
        (payload / "launch.json").unlink()
    model = Mock(side_effect=AssertionError("must not construct model"))
    monkeypatch.setattr(r.core, "make_hf", model)
    with pytest.raises((ValueError, PermissionError)):
        r.run(payload, tmp_path / "snapshot", tmp_path / "never-created")
    model.assert_not_called()
    assert not (tmp_path / "never-created").exists()


def _baseline_worker_fixture(tmp_path):
    from tinymath.eval import baseline_runtime as r
    from tinymath.eval import baselines as b

    records = _baseline_authorized_records()
    rows, worker = b.collect(records["request"], _baseline_factory, lambda _: None)
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text("\n".join(json.dumps(row) for row in rows))
    worker.update(status="COMPLETE_NOT_BASELINE_ACCEPTANCE", protocol=b.PROTOCOL,
                  request_sha256=r.core.digest(records["request"]),
                  source_commit=records["request"]["bindings"]["source_commit"],
                  bindings=records["request"]["bindings"],
                  run_id=records["preflight"]["run_id"],
                  controller_preflight_sha256=r.core.digest(records["preflight"]),
                  freeze_sha256=r.core.digest(records["freeze"]),
                  authorization_sha256=r.core.digest(records["launch"]),
                  submission_sha256=r.core.digest(records["submission"]), worker_started_at=1001,
                  predictions_sha256=r.core.file_hash(predictions),
                  versions={p: r.core.SETTINGS[p] for p in (
                      "torch", "transformers", "tokenizers", "numpy")},
                  runtime=[{"gpu_name": "Tesla T4", "gpu_capability": [7, 5],
                            "cuda": r.core.SETTINGS["cuda"], "python": r.core.SETTINGS["python"],
                            "dtype": "torch.float16", "attention": "eager", "padding_side": "left",
                            "pad_token_id": 2, "tokenizer_eos_token_id": 2,
                            "driver_version": "synthetic-driver", "tf32_matmul": False,
                            "cudnn_benchmark": False, "deterministic_algorithms": False,
                            "model_class": "SYNTHETIC-TEST.Model",
                            "environment": records["request"]["bindings"]["runtime_environment"],
                            "cache_policy": "fresh dynamic cache per generate; "
                                            "no past_key_values supplied",
                            "parameter_dtype_counts": {"torch.float16": 1}}])
    return records, worker, predictions


@pytest.mark.parametrize("damage", ["none", "launch", "submission", "version", "gpu", "cache",
                                         "tokens", "start", "qualification", "deadline"])
def test_baseline_returned_evidence_verified_before_scoring(tmp_path, damage):
    from tinymath.eval import baseline_runtime as r

    records, worker, predictions = _baseline_worker_fixture(tmp_path)
    if damage in {"launch", "submission"}:
        worker["authorization_sha256" if damage == "launch" else "submission_sha256"] = "f" * 64
    elif damage == "version":
        worker["versions"]["transformers"] = "wrong"
    elif damage == "gpu":
        worker["runtime"][0]["gpu_name"] = "wrong"
    elif damage in {"cache", "tokens"}:
        rows = list(read_jsonl(predictions))
        if damage == "cache":
            rows[0]["effective_generation"]["model_kwargs"]["use_cache"] = False
        else:
            rows[0]["generated_token_ids"] = [43, 2]
        predictions.write_text("\n".join(json.dumps(row) for row in rows))
        worker["predictions_sha256"] = r.core.file_hash(predictions)
    elif damage == "start":
        worker.pop("worker_started_at")
    elif damage == "qualification":
        worker["qualifications"]["V0_zero_A"]["exact_tokens"] = 99
    elif damage == "deadline":
        worker["worker_seconds"] = 24000
    if damage == "none":
        assert len(r.verify_worker(records, worker, predictions)) == 2400
    else:
        with pytest.raises((ValueError, PermissionError)):
            r.verify_worker(records, worker, predictions)


def test_baseline_analysis_rejects_tamper_without_opening_gold(tmp_path, monkeypatch):
    from tinymath.data import loaders
    from tinymath.eval import baseline_runtime as r

    records, worker, _ = _baseline_worker_fixture(tmp_path)
    worker["authorization_sha256"] = "f" * 64
    (tmp_path / "receipt.json").write_text(json.dumps(worker))
    payload = _baseline_payload(tmp_path, records)
    loader = Mock(side_effect=AssertionError("gold must stay closed"))
    monkeypatch.setattr(loaders, "load_split", loader)
    with pytest.raises(ValueError, match="worker/controller"):
        r.analyze(payload, tmp_path, tmp_path / "analysis")
    loader.assert_not_called()


def test_baseline_submission_cli_creates_exact_one_window_and_no_retry(tmp_path, monkeypatch):
    from tinymath.eval import baseline_runtime as r

    records = _baseline_authorized_records()
    records.pop("submission")
    payload = _baseline_payload(tmp_path, records)
    monkeypatch.setattr(r, "preflight", lambda *a, **k: records["preflight"])
    monkeypatch.setattr(r.time, "time", lambda: 1000)
    r.main(["prepare-submission", "--payload", str(payload)])
    marker = (payload / "submission.json").read_bytes()
    r.main(["check-submission", "--payload", str(payload)])
    with pytest.raises(ValueError, match="four plain"):
        r.main(["prepare-submission", "--payload", str(payload)])
    assert (payload / "submission.json").read_bytes() == marker
    monkeypatch.setattr(r.time, "time", lambda: 1301)
    with pytest.raises(ValueError, match="submission window expired"):
        r.main(["check-submission", "--payload", str(payload)])


def test_baseline_real_preflight_uses_official_t28_checks_and_source_membership(
    controller_fixture, monkeypatch,
):
    import yaml

    from tinymath.eval import baseline_prepare as p
    from tinymath.eval import baseline_runtime as r

    f = controller_fixture
    tasks = yaml.safe_load((f.root / "tasks.yaml").read_text())
    tasks["tasks"]["T2.8"] = {"lead": "rija", "needs": ["T2.5"], "handoffs_in": ["HO-06"]}
    (f.root / "tasks.yaml").write_text(yaml.safe_dump(tasks))
    for hid in ("HO-04", "HO-07"):
        shutil.copyfile(f.root / "handoffs/HO-06.md", f.root / f"handoffs/{hid}.md")
    for source in p.SOURCES:
        (f.root / source).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(r.core.ROOT / source, f.root / source)
    f.git("add", ".")
    f.git("commit", "-qm", "synthetic T2.8 source and checks")
    f.git("fetch", "-q", "origin")
    request = _baseline_authorized_records()["request"]
    request["bindings"]["source_commit"] = f.git("rev-parse", "HEAD")
    request["bindings"]["source_files"] = {s: sha256_file(f.root / s) for s in p.SOURCES}
    receipt = r.preflight(request, "SYNTHETIC-baseline-official", root=f.root)
    r.validate_preflight(request, receipt)
    assert receipt["task"] == "T2.8"
    assert receipt["evidence"]["checks"][0]["arguments"] == ["T2.8"]
    assert "data/splits" not in receipt["coordination"]["files"]
    (f.root / "src/tinymath/eval/baselines.py").write_text("SYNTHETIC changed source")
    with pytest.raises(ValueError, match="clean current"):
        r.preflight(request, "SYNTHETIC-baseline-official", root=f.root)


def test_baseline_analysis_success_writes_four_runlogs_without_quadrupling_job_cost(
    tmp_path, monkeypatch,
):
    from tinymath.data import loaders
    from tinymath.eval import baseline_runtime as r
    from tinymath.eval import baselines as b

    records, worker, _ = _baseline_worker_fixture(tmp_path)
    payload = _baseline_payload(tmp_path, records)
    (tmp_path / "receipt.json").write_text(json.dumps(worker))
    monkeypatch.setattr(r.prep, "guard_preparation", Mock())
    monkeypatch.setattr(r, "verify_scoring_bindings", Mock())
    monkeypatch.setattr(r.core, "verify_files", Mock())
    original_hash = r.core.file_hash
    monkeypatch.setattr(r.core, "file_hash", lambda p:
                        "a" * 64 if str(p).endswith("gsm8k_val.jsonl") else original_hash(p))
    monkeypatch.setattr(loaders, "load_split", lambda name:
                        [{"id": i["id"], "gold_answer": "1"}
                         for i in records["request"]["items"]] if name == "gsm8k_val" else [])
    monkeypatch.setattr(b, "score_with_policy", lambda *a, **k:
                        SimpleNamespace(correct=False, format_failure=True, truncated=False))
    out = tmp_path / "analysis"
    summary = r.analyze(payload, tmp_path, out)
    assert summary.exists()
    logs = [json.loads(p.read_text()) for p in (out / "results/runs").glob("*.json")]
    assert len(logs) == 4
    assert all(log["source_sample_count"] == 500 for log in logs)
    assert all(log["gpu_hours"] is None and log["wall_time_s"] is None for log in logs)
    assert len({log["validation_metrics"][0]["shared_job_id"] for log in logs}) == 1
def test_wsp_sparse_column_projection_is_bounded_and_exactly_reversible(tmp_path):
    from tinymath.eval.wsp import column_edit, reconstruct

    original = np.arange(1, 25, dtype=np.float16).reshape(4, 6)
    edited, patch, metrics = column_edit(original, [2], .1, total_parameters=10000,
                                        direction=np.array([1., 0., 0., 0.]))
    assert metrics["changed_elements"] == 1
    assert np.array_equal(original, np.arange(1, 25, dtype=np.float16).reshape(4, 6))
    artifact = tmp_path / "patch.npz"
    np.savez(artifact, **patch)
    with np.load(artifact, allow_pickle=False) as saved:
        loaded = {key: saved[key] for key in saved.files}
    assert np.array_equal(reconstruct(original, loaded), edited)
    assert np.array_equal(reconstruct(edited, loaded, reverse=True), original)


def test_wsp_count_actual_elements_not_rank_and_refuse_wrong_direction():
    from tinymath.eval.wsp import column_edit

    weight = np.ones((4, 6), dtype=np.float32)
    with pytest.raises(ValueError, match="0.1%"):
        column_edit(weight, [1, 2], .1, total_parameters=1000)
    with pytest.raises(ValueError, match="hidden dimension"):
        column_edit(weight, [1], .1, total_parameters=10000, direction=np.ones(6))
    with pytest.raises(ValueError):
        column_edit(weight, [1, 1], .1, total_parameters=10000)


def test_wsp_calibration_requires_complete_exclusions_and_frozen_repetition():
    from tinymath.eval.wsp import calibration_ids, repeated

    ids = [f"synthetic-train-{i:03}" for i in range(100)]
    ledger = {"complete": True, "source_reference": "synthetic fixture only",
              "excluded_ids": ids[5:25]}
    selected = calibration_ids(ids, ids[:5], ledger)
    assert len(selected) == 50 and not set(selected) & set(ids[:25])
    assert selected == calibration_ids(list(reversed(ids)), ids[:5], ledger)
    ledger["complete"] = False
    with pytest.raises(PermissionError):
        calibration_ids(ids, ids[:5], ledger)
    assert repeated(list(range(8)) * 3)
    assert not repeated(list(range(8)) * 2)
    assert not repeated([1] * 23)


def test_wsp_calibration_condition_and_length_summary_are_unambiguous():
    from tinymath.eval.wsp import resolve_calibration_condition, token_length_summary

    assert resolve_calibration_condition(None) == "WSP-C0"
    assert resolve_calibration_condition({"attempt": 1}) == "WSP-C1"
    assert resolve_calibration_condition({"attempt": 2}) == "WSP-C2"
    with pytest.raises(ValueError, match="conflicts"):
        resolve_calibration_condition({"attempt": 2}, "WSP-C1")
    assert token_length_summary([1, 2, 3, 4]) == {
        "mean": 2.5, "median": 2.5, "p95_nearest_rank": 4, "max": 4,
    }


@pytest.mark.parametrize("variant", ("V0_zero_A", "V0_five_A", "V1_A", "V2", "V3b"))
def test_schema2_synthetic_final(five_shot_final_repository, variant):
    from tinymath.eval import final_eval
    from tinymath.eval.evaluator import GenResult

    root, plan, reader = five_shot_final_repository
    base = plan["configs"][0]
    baseline = base["checkpoints"]["0"]
    configs = []
    for name, (prompt, shots) in final_eval.SUBMISSION_CONFIGS.items():
        binding = baseline
        if name in ("V2", "V3b"):
            checkpoint = root / f"checkpoints/{name}/fake"
            checkpoint.mkdir(parents=True)
            (checkpoint / "weights.bin").write_bytes(name.encode())
            binding = {
                "path": checkpoint.relative_to(root).as_posix(),
                "sha256": final_eval.checkpoint_digest(checkpoint),
            }
        configs.append(dict(
            base, config_id=name, prompt_id=prompt, n_fewshot=shots, seeds=[0],
            checkpoints={"0": binding}, decoding=dict(base["decoding"], batch_size=4),
        ))
    dataset = plan["datasets"]["gsm8k_test"]
    plan.update(schema_version=2, datasets={"gsm8k_test": dataset}, configs=configs)
    fixture = root / dataset["path"]
    write_jsonl(fixture, [
        {"id": f"synthetic_{i}", "question": "What is 2+3?",
         "gold_answer": "5", "solution": "Synthetic"}
        for i in range(1319)
    ])
    dataset.update(rows=1319, sha256=sha256_file(fixture))
    _final_refreeze(root, plan)

    def generate(prompts, params):
        return [GenResult(r"\boxed{4}", "stop", 5) for _ in prompts]

    output, summary_path = final_eval.run_final(
        variant, 0, root=root, tokenizer=Tokenizer(), generate_fn=generate,
    )
    summary = json.loads(summary_path.read_bytes())
    chosen = next(config for config in configs if config["config_id"] == variant)
    assert set(summary["datasets"]) == {"gsm8k_test"}
    assert summary["datasets"]["gsm8k_test"]["accuracy"] == 0
    assert summary["checkpoint_sha256"] == chosen["checkpoints"]["0"]["sha256"]
    assert summary["freeze_commit"] == _final_git(root, "rev-parse", "freeze^{commit}")
    assert summary["frozen_configs_sha256"] == sha256_file(root / "frozen_configs.json")
    assert summary["generation_mode"] == "fixture_injected"
    assert {p.name for p in output.glob("*.jsonl")} == {"gsm8k_test.jsonl"}
    assert len(list(read_jsonl(output / "gsm8k_test.jsonl"))) == 1319

    journal_path = root / f"results/final/model_only/.locks/{variant}.lock.json"
    journal = json.loads(journal_path.read_bytes())
    assert journal["attempts"]["0"]["status"] == "complete"
    assert journal["frozen_configs_sha256"] == summary["frozen_configs_sha256"]
    assert journal["attempts"]["0"]["freeze_commit"] == summary["freeze_commit"]
    with pytest.raises(final_eval.FinalEvalIncident, match="rerun refused"):
        final_eval.run_final(
            variant, 0, root=root, tokenizer=Tokenizer(), generate_fn=generate,
        )
    assert json.loads(journal_path.read_bytes()) == journal
    assert [call.args[0] for call in reader.call_args_list if call.kwargs.get("final")] == [
        "gsm8k_test"
    ]


@pytest.mark.parametrize("bad_cache", [False, True])
def test_canonical_final_adapter_bridge(tmp_path, monkeypatch, bad_cache):
    from tinymath.eval import canonical_hf, final_eval

    path = tmp_path / "checkpoints/base"
    path.mkdir(parents=True)
    (path / "weights.bin").write_bytes(b"synthetic")
    binding = {"path": "checkpoints/base", "sha256": final_eval.checkpoint_digest(path)}
    plan = {"tokenizer_revision": canonical_hf.REVISION, "configs": [
        {"config_id": "V0_zero_A", "checkpoints": {"0": binding}},
    ]}
    tokenizer = SimpleNamespace(eos_token_id=2, encode=lambda text, **kw: [len(text)])
    loader = Mock(return_value=tokenizer)
    transformers = ModuleType("transformers")
    transformers.AutoTokenizer = SimpleNamespace(from_pretrained=loader)
    monkeypatch.setitem(sys.modules, "transformers", transformers)
    seed = Mock()
    monkeypatch.setattr(final_eval, "set_all_seeds", seed)
    settings = canonical_hf.SETTINGS
    observed = dict(settings, dtype="torch.float16", tokenizer_eos_token_id=2)
    cache = None if bad_cache else "transformers.cache_utils.DynamicCache"

    def make(request, model, tokenizer_root, runtime_sink):
        assert request == {"settings": settings}
        assert model == tokenizer_root == path
        runtime_sink(observed)

        def generate(items):
            assert items == [{"prompt": "synthetic", "input_token_ids": [9]}]
            return [{
                "raw_output": "4", "finish_reason": "stop", "n_output_tokens": 1,
                "input_token_ids": [9], "attention_mask": [1], "left_pad_count": 0,
                "effective_generation": {"model_kwargs": {
                    "use_cache": True, "cache_class": cache,
                }},
            }]

        return generate

    monkeypatch.setattr(canonical_hf, "make_hf", make)
    chosen, adapter, runtime = final_eval._canonical_final_backend(tmp_path, plan, path)
    assert chosen is tokenizer and runtime == observed
    loader.assert_called_once_with(path, local_files_only=True, trust_remote_code=False)
    params = {"max_new_tokens": 512, "temperature": 0, "seed": 0, "stop": "eos"}
    if bad_cache:
        with pytest.raises(ValueError, match="dynamic cache"):
            adapter(["synthetic"], params)
    else:
        assert adapter(["synthetic"], params) == [evaluator.GenResult("4", "stop", 1)]
    seed.assert_called_once_with(0)
