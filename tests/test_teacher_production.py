"""Synthetic injected HTTP only; production scheduler remains real stdlib HTTP."""
import io
import json
import socket
import threading
import urllib.error
from copy import deepcopy
from unittest.mock import patch

from test_teacher_standard_transport import StandardTransportTests

from tinymath.teacher import standard_transport as transport
from tinymath.teacher.preparation import SETTINGS, digest
from tinymath.teacher.production import build_pilot_manifest


class ProductionTests(StandardTransportTests):
    def configure_two(self):
        second = deepcopy(self.manifest['requests'][0])
        second['candidate'] = 1
        del second['logical_id']
        second['logical_id'] = digest(second)
        self.manifest['requests'].append(second)
        self.envelope.update(max_requests=2, max_concurrency=2)
        self.envelope['manifest_sha256'] = digest(self.manifest)
        self.authorize_changes()

    def run_concurrent(self, **kwargs):
        with patch.dict('os.environ', {'TINYMATH_LEAD':'rayyan'}, clear=True):
            return transport.run_standard(self.root, self.manifest, self.envelope,
                self.authorization, self.path, runner=self.runner, git_fn=self.git,
                key_reader=self.key, opener=self.opener, clock=lambda:100, **kwargs)

    def prepare_one_full_request(self):
        """Build a synthetic full run with one frozen reuse and one new slot."""
        self.configure_two()
        self.authorize_changes()
        pilot_state = self.run_concurrent()
        prior = {'manifest':deepcopy(self.manifest), 'envelope':deepcopy(self.envelope),
                 'authorization':deepcopy(self.authorization), 'state':pilot_state}
        keep = self.manifest['requests'][1]['logical_id']
        prior['state']['records'] = {keep:prior['state']['records'][keep]}
        prior['state']['counts'] = {}
        prior['state']['spent_microusd'] = prior['state']['records'][keep]['cost_microusd']
        self.path = self.root / 'full.json'
        self.envelope.update(stage='full', ledger_relative_path='full.json',
            reuse_source={key+'_sha256':digest(value) for key,value in prior.items()})
        self.envelope['reuse_policy'] = {'successful_candidates':1,'completed_count_receipts':0}
        self.authorize_changes()
        self.opener.reset_mock()
        self.key.reset_mock()
        return prior

    def recovery_record(self, original):
        plan = {
            'task':'T3.5','stage':'full','source_commit':self.envelope['source_commit'],
            'manifest_sha256':digest(self.manifest),'envelope_sha256':digest(self.envelope),
            'logical_id':original['logical_id'],'original_intent_sha256':digest(original),
            'recovery_attempt_id':'T35-FULL-RECOVERY-20261206-001',
            'replacement_attempt_number':2,'max_replacements':1,
            'unresolved_reservation_microusd':original['reservation_microusd'],
            'possible_duplicate_spend_cap_microusd':original['reservation_microusd'],
            'disposition':'unresolved_possible_processing'}
        human = {'human':'rayyan','basis':'direct_project_lead_instruction',
            'reference':'User authorization to implement a documented recovery and resume T3.5.',
            'subject_sha256':digest(plan)}
        human['record_sha256'] = digest(human)
        return {'plan':plan,'human_authorization':human}

    def test_ambiguous_original_replaced_once_and_resumes_without_duplicate(self):
        prior = self.prepare_one_full_request()
        self.opener.side_effect = TimeoutError('synthetic original timeout')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior)
        before = json.loads(self.path.read_text())
        logical = self.manifest['requests'][0]['logical_id']
        original = deepcopy(before['records'][logical])
        auth = self.recovery_record(original)
        self.opener.side_effect = self.response
        state = self.run_concurrent(prior=prior,recovery_authorization=auth)
        self.assertEqual(state['unresolved_submissions'][logical]['intent'],original)
        self.assertEqual(state['unresolved_submissions'][logical]['disposition'],
                         'unresolved_possible_processing')
        self.assertEqual(state['reserved_microusd'],original['reservation_microusd'])
        replacement = state['records'][logical]
        self.assertEqual(replacement['status'],'completed')
        self.assertEqual(replacement['attempt'],2)
        self.assertEqual(replacement['attempt_id'],auth['plan']['recovery_attempt_id'])
        self.assertEqual(replacement['replaces_unresolved_attempt_sha256'],digest(original))
        self.assertTrue(replacement['possible_duplicate_provider_processing'])
        self.assertEqual(len(state['records']),2)
        self.assertEqual(state['recovery_attempts'][replacement['attempt_id']]['status'],'completed')
        calls = self.opener.call_count
        self.run_concurrent(prior=prior,recovery_authorization=auth)
        self.assertEqual(self.opener.call_count,calls)

    def test_ambiguous_replacement_retains_both_reserves_and_never_third_posts(self):
        prior = self.prepare_one_full_request()
        self.opener.side_effect = TimeoutError('synthetic original timeout')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior)
        ledger = json.loads(self.path.read_text())
        logical = self.manifest['requests'][0]['logical_id']
        auth = self.recovery_record(ledger['records'][logical])
        self.opener.side_effect = TimeoutError('synthetic replacement timeout')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior,recovery_authorization=auth)
        saved = json.loads(self.path.read_text())
        self.assertEqual(saved['reserved_microusd'],2*auth['plan']['unresolved_reservation_microusd'])
        self.assertEqual(saved['unresolved_submissions'][logical]['intent'],ledger['records'][logical])
        self.assertEqual(saved['records'][logical]['attempt'],2)
        calls = self.opener.call_count
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior,recovery_authorization=auth)
        self.assertEqual(self.opener.call_count,calls)

    def test_replacement_reservation_counts_original_possible_duplicate_liability(self):
        prior = self.prepare_one_full_request()
        row = self.manifest['requests'][0]
        liability = transport.usage_cost({'input_tokens':row['input_tokens_bound'],
            'output_tokens':SETTINGS['max_output_tokens']},self.envelope['prices'])
        self.envelope['stage_cap_microusd'] = liability
        self.authorize_changes()
        self.opener.side_effect = TimeoutError('synthetic original timeout')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior)
        ledger = json.loads(self.path.read_text())
        logical = row['logical_id']
        self.assertEqual(ledger['records'][logical]['reservation_microusd'],liability)
        auth = self.recovery_record(ledger['records'][logical])
        self.opener.reset_mock()
        self.key.reset_mock()
        self.opener.side_effect = self.response
        with self.assertRaisesRegex(PermissionError,'stage liability cap exceeded'):
            self.run_concurrent(prior=prior,recovery_authorization=auth)
        saved = json.loads(self.path.read_text())
        self.assertEqual(saved['reserved_microusd'],liability)
        self.assertEqual(saved['recovery_attempts'][auth['plan']['recovery_attempt_id']]['status'],
                         'authorized_not_submitted')
        self.opener.assert_not_called()
        self.assertEqual(len(saved['unresolved_submissions']),1)

    def test_confirmed_dns_failure_preserves_evidence_then_resumes_authorized_slot(self):
        prior = self.prepare_one_full_request()
        self.opener.side_effect = TimeoutError('synthetic original timeout')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior)
        ledger = json.loads(self.path.read_text())
        logical = self.manifest['requests'][0]['logical_id']
        auth = self.recovery_record(ledger['records'][logical])
        self.opener.side_effect = urllib.error.URLError(socket.gaierror(11001,'getaddrinfo failed'))
        with self.assertRaises(transport.ConfirmedNotSubmitted):
            self.run_concurrent(prior=prior,recovery_authorization=auth)
        after_dns = json.loads(self.path.read_text())
        event = after_dns['recovery_attempts'][auth['plan']['recovery_attempt_id']]
        self.assertEqual(event['status'],'authorized_not_submitted')
        self.assertEqual(len(event['pre_submission_failures']),1)
        failure = event['pre_submission_failures'][0]
        self.assertEqual(failure['status'],'not_submitted')
        self.assertEqual(failure['submission_evidence']['kind'],'local_dns_resolution_failure')
        self.assertFalse(failure['submission_evidence']['provider_http_exchange'])
        self.assertNotIn(logical,after_dns['records'])
        self.assertEqual(after_dns['reserved_microusd'],auth['plan']['unresolved_reservation_microusd'])

        self.opener.side_effect = self.response
        resumed = self.run_concurrent(prior=prior,recovery_authorization=auth)
        replacement = resumed['records'][logical]
        self.assertEqual(replacement['status'],'completed')
        self.assertEqual(replacement['attempt_id'],auth['plan']['recovery_attempt_id'])
        self.assertEqual(len(resumed['recovery_attempts'][replacement['attempt_id']]
                             ['pre_submission_failures']),1)

    def test_restart_reconciles_legacy_saved_dns_error_before_resume(self):
        prior = self.prepare_one_full_request()
        self.opener.side_effect = TimeoutError('synthetic original timeout')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior)
        state = json.loads(self.path.read_text())
        logical = self.manifest['requests'][0]['logical_id']
        auth = self.recovery_record(state['records'][logical])
        self.opener.side_effect = TimeoutError('simulated old-client post-connect error')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior,recovery_authorization=auth)

        state = json.loads(self.path.read_text())
        replacement = state['records'][logical]
        replacement.update(error='<urlopen error [Errno 11001] getaddrinfo failed>',
                           http_status=None,response_id=None,headers=None)
        state['recovery_attempts'][auth['plan']['recovery_attempt_id']]['status']='ambiguous'
        self.path.write_text(json.dumps(state))
        # Later launch rebinding must not rewrite the earlier saved intent's stage hash.
        self.envelope['source_commit']='b'*40
        self.authorize_changes()
        self.git=lambda *args: '' if args[0]=='status' else 'b'*40
        auth['plan']['source_commit']='b'*40
        auth['plan']['envelope_sha256']=digest(self.envelope)
        auth['human_authorization']['subject_sha256']=digest(auth['plan'])
        auth['human_authorization']['record_sha256']=digest(
            {k:v for k,v in auth['human_authorization'].items() if k!='record_sha256'})
        state['binding_sha256']=digest({'envelope':self.envelope,
                                        'authorization':self.authorization})
        self.path.write_text(json.dumps(state))
        self.opener.side_effect = self.response
        resumed = self.run_concurrent(prior=prior,recovery_authorization=auth)
        self.assertEqual(resumed['records'][logical]['status'],'completed')
        self.assertEqual(len(resumed['confirmed_not_submitted']),1)
        self.assertEqual(resumed['confirmed_not_submitted'][0]['intent_sha256'],
                         digest(replacement))
        self.assertEqual(resumed['reserved_microusd'],auth['plan']['unresolved_reservation_microusd'])

    def test_unrelated_unknown_is_preserved_while_other_manifest_slots_resume(self):
        prior = self.prepare_one_full_request()
        third = deepcopy(self.manifest['requests'][1])
        third['candidate'] = 2
        third['logical_id'] = digest({k:v for k,v in third.items() if k!='logical_id'})
        self.manifest['requests'].append(third)
        self.envelope.update(max_requests=3,max_concurrency=1,
                             stage_cap_microusd=20000,
                             manifest_sha256=digest(self.manifest))
        self.authorize_changes()
        logical = self.manifest['requests'][0]['logical_id']
        other = third['logical_id']
        self.opener.side_effect = TimeoutError('synthetic original timeout')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent(prior=prior)
        state = json.loads(self.path.read_text())
        original = state['records'][logical]
        auth = self.recovery_record(original)

        liability = transport.usage_cost({'input_tokens':third['input_tokens_bound'],
            'output_tokens':SETTINGS['max_output_tokens']},self.envelope['prices'])
        state['records'][other] = {'logical_id':other,'status':'ambiguous','attempt':1,
            'submitted_at':101,'reservation_microusd':liability,
            'request_body':{**deepcopy(third['body']),'metadata':{
                'logical_id':other,'attempt':'1','stage_sha256':digest(self.envelope)}},
            'error':'Remote end closed connection without response'}
        state['reserved_microusd'] += liability
        self.path.write_text(json.dumps(state))

        self.opener.reset_mock()
        self.opener.side_effect = self.response
        resumed = self.run_concurrent(prior=prior,recovery_authorization=auth)
        self.assertEqual(resumed['records'][logical]['status'],'completed')
        self.assertEqual(resumed['records'][other]['status'],'ambiguous')
        self.assertEqual(resumed['records'][other]['error'],
                         'Remote end closed connection without response')
        self.assertEqual(self.opener.call_count,1)
        self.assertEqual(resumed['reserved_microusd'],
                         auth['plan']['unresolved_reservation_microusd']+liability)

    def test_two_posts_overlap_and_resume_skips(self):
        self.configure_two()
        barrier = threading.Barrier(2)
        def response(request, timeout):
            barrier.wait(timeout=5)
            body = json.loads(request.data)
            response = io.BytesIO(json.dumps({'id':'resp_'+body['metadata']['logical_id'],
                'model':SETTINGS['model'], 'status':'completed',
                'output':[{'type':'message','role':'assistant','content':[
                    {'type':'output_text','text':'The final answer is 2'}]}],
                'usage':{'input_tokens':10,'output_tokens':4}}).encode())
            response.headers = {'x-request-id':'synthetic'}
            response.status = 200
            return response
        self.opener.side_effect = response
        state = self.run_concurrent()
        self.assertEqual(len(state['records']),2)
        self.assertEqual(state['reserved_microusd'],0)
        self.assertEqual(state['spent_microusd'],80)
        self.run_concurrent()
        self.assertEqual(self.opener.call_count,2)

    def test_unknown_retains_liability_blocks_resume(self):
        self.opener.side_effect = TimeoutError('synthetic')
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent()
        with self.assertRaises((PermissionError, transport.AmbiguousSubmission)):
            self.run_concurrent()
        self.assertEqual(self.opener.call_count,1)
        self.assertGreater(json.loads(self.path.read_text())['reserved_microusd'],0)

    def test_inflight_cap_checked_before_second_post(self):
        self.configure_two()
        self.envelope['stage_cap_microusd'] = 3900
        self.authorize_changes()
        entered = threading.Event()
        release = threading.Event()
        def response(request, timeout):
            entered.set()
            release.wait(0.2)
            raise TimeoutError('synthetic')
        self.opener.side_effect = response
        with self.assertRaises((PermissionError,transport.AmbiguousSubmission)):
            self.run_concurrent()
        self.assertLessEqual(self.opener.call_count,1)

    def test_pilot_manifest_seeded_question_only(self):
        rows = [{'id':f'train_{n:03}', 'question':f'Synthetic question {n}?',
                 'gold_answer':'PRIVATE_GOLD_SENTINEL','solution':'PRIVATE_SOLUTION_SENTINEL'}
                for n in range(300)]
        root = __import__('pathlib').Path(__file__).resolve().parents[1]
        one = build_pilot_manifest(rows, lambda body:20, root=root)
        two = build_pilot_manifest(list(reversed(rows)), lambda body:20, root=root)
        self.assertEqual(one,two)
        self.assertEqual(len(one['requests']),1000)
        self.assertEqual(len({r['problem_id'] for r in one['requests']}),250)
        self.assertNotIn('PRIVATE_GOLD',json.dumps(one))
        self.assertNotIn('PRIVATE_SOLUTION',json.dumps(one))

    def test_scheduler_blocked_before_key_and_ledger(self):
        self.runner.return_value.returncode = 10
        with self.assertRaises(PermissionError):
            self.run_concurrent()
        self.key.assert_not_called()
        self.opener.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_scheduler_preserves_two_signature_guard(self):
        del self.authorization['human_authorizations']['rija']
        with self.assertRaises(PermissionError):
            self.run_concurrent()
        self.key.assert_not_called()
        self.opener.assert_not_called()
        self.assertFalse(self.path.exists())


class CountAndReuseTests(ProductionTests):
    def configure_counts(self, phase='preflight'):
        self.envelope['count_policy'] = {
            'phase':phase, 'max_count_requests':1, 'max_generation_requests':1,
            'count_charge_microusd':0,
            'count_charge_reference':'SYNTHETIC EXPLICIT ZERO PRICE AUTHORITY'}
        self.authorize_changes()
        self.opener.side_effect = self.count_or_generate

    def count_or_generate(self, request, timeout):
        body = json.loads(request.data)
        if request.full_url.endswith('/input_tokens'):
            self.assertEqual(set(body),{'model','input','tools','tool_choice'})
            raw = {'object':'response.input_tokens','input_tokens':10}
        else:
            raw = {'id':'resp_'+body['metadata']['logical_id'], 'model':SETTINGS['model'],
                'status':'completed', 'output':[{'type':'message','role':'assistant','content':[
                    {'type':'output_text','text':'The final answer is 2'}]}],
                'usage':{'input_tokens':10,'output_tokens':4}}
        response = io.BytesIO(json.dumps(raw).encode())
        response.headers = {'x-request-id':'synthetic_count_or_response'}
        response.status = 200
        return response

    def test_count_then_generate_and_resume_no_duplicates(self):
        self.configure_counts()
        state = self.run_concurrent()
        self.assertEqual(self.opener.call_count,2)
        self.assertEqual(len(state['counts']),1)
        self.assertEqual(state['spent_microusd'],40)
        self.assertEqual(next(iter(state['counts'].values()))['input_tokens'],10)
        self.run_concurrent()
        self.assertEqual(self.opener.call_count,2)

    def test_first_candidate_counts_and_generates_once_before_remaining_inputs(self):
        self.configure_two()
        self.configure_counts('pilot')
        self.envelope['count_policy'].update(max_count_requests=2, max_generation_requests=2)
        self.envelope['first_candidate_capability_check'] = True
        self.authorize_changes()
        state = self.run_concurrent()
        self.assertEqual(len(state['records']), 2)
        calls = self.opener.call_args_list
        self.assertEqual(len(calls), 3)
        self.assertTrue(calls[0].args[0].full_url.endswith('/input_tokens'))
        self.assertEqual(json.loads(calls[1].args[0].data)['metadata']['logical_id'],
                         self.manifest['requests'][0]['logical_id'])
        self.run_concurrent()
        self.assertEqual(self.opener.call_count, 3)

    def test_pilot_imports_counts_without_resending_them(self):
        self.configure_counts('pilot')
        row = self.manifest['requests'][0]
        raw = {'object': 'response.input_tokens', 'input_tokens': 10}
        bundle = {'records': {transport.count_id(row): {
            'status': 'completed', 'request_body': transport.count_body(row),
            'raw_response': raw, 'raw_response_sha256': digest(raw), 'input_tokens': 10}}}
        (self.root / 'counts.json').write_text(json.dumps(bundle))
        self.envelope.update(count_receipts_sha256=digest(bundle),
                             count_receipts_relative_path='counts.json',
                             first_candidate_capability_check=True)
        self.authorize_changes()
        self.run_concurrent()
        self.assertEqual(self.opener.call_count, 1)
        self.assertEqual(self.opener.call_args.args[0].full_url, transport.ENDPOINT)
        self.run_concurrent()
        self.assertEqual(self.opener.call_count, 1)

    def test_count_price_evidence_missing_before_key(self):
        self.configure_counts()
        self.envelope['count_policy']['count_charge_reference'] = ''
        self.authorize_changes()
        with self.assertRaises(PermissionError):
            self.run_concurrent()
        self.key.assert_not_called()
        self.opener.assert_not_called()

    def test_count_schema_or_ceiling_drift_blocks_generation_and_restart(self):
        self.configure_counts()
        def bad_count(request, timeout):
            response = io.BytesIO(json.dumps({'object':'response.input_tokens',
                                             'input_tokens':21}).encode())
            response.headers = {}
            response.status = 200
            return response
        self.opener.side_effect = bad_count
        with self.assertRaises(transport.AmbiguousSubmission):
            self.run_concurrent()
        with self.assertRaises((PermissionError,transport.AmbiguousSubmission)):
            self.run_concurrent()
        self.assertEqual(self.opener.call_count,1)
        self.assertEqual(json.loads(self.path.read_text())['records'],{})

    def test_preflight_request_and_dollar_hard_caps_before_key(self):
        self.configure_counts()
        for field,value in [('stage_cap_microusd',10001),('count_policy',{
                **self.envelope['count_policy'],'max_generation_requests':2})]:
            original = deepcopy(self.envelope)
            self.envelope[field] = value
            self.authorize_changes()
            with self.assertRaises(PermissionError):
                self.run_concurrent()
            self.envelope = original
        self.key.assert_not_called()
        self.opener.assert_not_called()

    def test_count_and_generation_run_without_project_rate_numbers(self):
        self.configure_counts()
        state = self.run_concurrent()
        self.assertEqual(self.opener.call_count, 2)
        self.assertEqual(len(state['counts']), 1)
        self.assertEqual(len(state['records']), 1)

    def prepare_full_reuse(self):
        self.configure_two()
        self.configure_counts('pilot')
        self.envelope['count_policy'].update(max_count_requests=2,max_generation_requests=2)
        self.authorize_changes()
        pilot_state = self.run_concurrent()
        prior = {'manifest':deepcopy(self.manifest), 'envelope':deepcopy(self.envelope),
                 'authorization':deepcopy(self.authorization), 'state':pilot_state}
        self.path = self.root / 'full.json'
        self.envelope.update(stage='full', ledger_relative_path='full.json',
            reuse_source={key+'_sha256':digest(value) for key,value in prior.items()})
        self.envelope['count_policy']['phase'] = 'full'
        self.envelope['reuse_policy'] = {
            'successful_candidates': 2, 'completed_count_receipts': 1}
        self.authorize_changes()
        self.opener.reset_mock()
        self.key.reset_mock()
        return prior

    def test_full_reuses_all_successes_without_correctness_cherry_pick(self):
        prior = self.prepare_full_reuse()
        state = self.run_concurrent(prior=prior)
        self.assertEqual(len(state['records']),2)
        self.assertEqual(state['spent_microusd'],0)
        self.assertEqual(state['reserved_microusd'],0)
        for record in state['records'].values():
            self.assertFalse(record['billable_this_stage'])
            self.assertEqual(record['prior_cost_microusd'],40)
            self.assertEqual(record['prior_usage'],record['usage'])
            self.assertEqual(record['reused_from']['raw_response_sha256'],
                             digest(record['raw_response']))
        self.run_concurrent(prior=prior)
        self.opener.assert_not_called()
        self.key.assert_not_called()

    def test_full_missing_or_tampered_prior_blocks_before_key(self):
        prior = self.prepare_full_reuse()
        with self.assertRaises(PermissionError):
            self.run_concurrent()
        prior['state']['records'][next(iter(prior['state']['records']))]['text'] = 'tamper'
        with self.assertRaises(PermissionError):
            self.run_concurrent(prior=prior)
        self.opener.assert_not_called()
        self.key.assert_not_called()

    def test_full_prefix_and_candidate_ids_survive_changed_liability_ceiling(self):
        from tinymath.teacher.production import build_full_manifest
        root = __import__('pathlib').Path(__file__).resolve().parents[1]
        rows = [{'id':f'train_{n:04}', 'question':f'Synthetic question {n}?'}
                for n in range(2100)]
        pilot = build_pilot_manifest(rows,lambda body:20,root=root)
        full = build_full_manifest(rows,lambda body:30,root=root,problems=2000)
        self.assertEqual([r['problem_id'] for r in pilot['requests'][::4]],
                         [r['problem_id'] for r in full['requests'][:500:2]])
        self.assertEqual([r['logical_id'] for r in pilot['requests'] if r['candidate']<2],
                         [r['logical_id'] for r in full['requests'][:500]])
