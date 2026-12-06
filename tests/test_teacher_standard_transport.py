"""Synthetic HTTP fixtures; no dataset, key or network is accessed."""

import io
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tinymath.teacher import standard_transport as transport
from tinymath.teacher.preparation import SETTINGS, digest


class StandardTransportTests(unittest.TestCase):
    def test_completed_full_parent_stops_before_credentials_and_post(self):
        self.envelope["stage"] = "full"
        self.authorize_changes()
        self.runner.return_value = SimpleNamespace(returncode=20, stdout="already done", stderr="")
        with self.assertRaises(PermissionError):
            self.submit()
        self.key.assert_not_called()
        self.opener.assert_not_called()

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.path = self.root / "ledger.json"
        row = {"problem_id": "synthetic_train_1", "candidate": 0,
               "input_tokens_bound": 20,
               "body": {**deepcopy(SETTINGS), "input": [
                   {"role": "user", "content": "Synthetic arithmetic question?"}]}}
        row["logical_id"] = digest(row)
        self.manifest = {"split": "gsm8k_train", "renderer_sha256": "b" * 64,
                         "requests": [row]}
        self.envelope = {
            "task": "T3.5", "stage": "pilot", "source_commit": "a" * 40,
            "manifest_sha256": digest(self.manifest), "settings_sha256": digest(SETTINGS),
            "expires_at": 1000, "max_requests": 1, "max_attempts_per_request": 1,
            "max_concurrency": 1, "timeout_seconds": 30,
            "stage_cap_microusd": 10000,
            "prices": {"input": "2", "cached_input": "1", "output": "5"},
            "price_reference": "SYNTHETIC PRICE FIXTURE",
            "transfer_authorized": True,
            "ledger_relative_path": "ledger.json",
        }
        self.authorization = {"stage": "LAUNCH", "request_sha256": digest(self.envelope),
                              "human_authorizations": {}}
        for human in ("rayyan", "rija"):
            self.authorization["human_authorizations"][human] = {
                "human": human, "stage": "LAUNCH", "subject_sha256": digest(self.envelope),
                "reference": "SYNTHETIC AUTHORIZATION ONLY", "record_sha256": "c" * 64}
        self.runner = Mock(return_value=SimpleNamespace(returncode=0, stdout="", stderr=""))
        self.git = lambda *args: "" if args[0] == "status" else "a" * 40
        self.key = Mock(return_value="synthetic-test-credential")
        self.opener = Mock(side_effect=self.response)

    def response(self, request, timeout):
        self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
        self.assertEqual(request.method, "POST")
        body = json.loads(request.data)
        self.assertEqual({k: body[k] for k in SETTINGS}, SETTINGS)
        self.assertIn(body["metadata"]["attempt"], {"1", "2"})
        logical_id = self.manifest["requests"][0]["logical_id"]
        intent = json.loads(self.path.read_text())["records"][logical_id]
        self.assertEqual(intent["status"], "ambiguous")
        self.assertEqual(body["metadata"]["attempt"], str(intent["attempt"]))
        if intent["attempt"] == 2:
            self.assertEqual(body["metadata"]["attempt_id"], intent["attempt_id"])
        response = io.BytesIO(json.dumps({
            "id": "resp_synthetic_1", "model": SETTINGS["model"], "status": "completed",
            "output": [{"type": "reasoning", "summary": []},
                       {"type": "message", "role": "assistant", "content": [
                           {"type": "output_text", "text": "Synthetic answer 2"}]}],
            "usage": {"input_tokens": 10, "output_tokens": 4,
                      "input_tokens_details": {"cached_tokens": 2}, "total_tokens": 14},
        }).encode())
        response.headers = {"x-request-id": "req_fixture", "x-ratelimit-remaining-requests": "1"}
        response.status = 200
        return response

    def submit(self, **kwargs):
        with patch.dict("os.environ", {"TINYMATH_LEAD": "rayyan"}, clear=True):
            return transport.submit_standard(
                self.root, self.manifest, self.manifest["requests"][0]["logical_id"],
                self.envelope, self.authorization, self.path,
                runner=self.runner, git_fn=self.git, key_reader=self.key,
                opener=self.opener, clock=lambda: 100, **kwargs)

    def test_success_durable_intent_actual_usage_headers_and_restart_skip(self):
        result = self.submit()
        self.assertEqual(result["text"], "Synthetic answer 2")
        self.assertEqual(result["cost_microusd"], 38)
        self.assertEqual(result["headers"]["x-request-id"], "req_fixture")
        self.assertEqual(result["raw_response"]["usage"]["total_tokens"], 14)
        self.key.reset_mock()
        self.assertEqual(self.submit(), result)
        self.assertEqual(self.opener.call_count, 1)
        self.key.assert_not_called()

    def test_blocked_parent_before_key_network_or_ledger(self):
        self.runner.return_value.returncode = 10
        with self.assertRaises(PermissionError):
            self.submit()
        self.key.assert_not_called()
        self.opener.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_timeout_retains_reservation_and_restart_never_resubmits(self):
        self.opener.side_effect = TimeoutError("synthetic timeout")
        with self.assertRaises(transport.AmbiguousSubmission):
            self.submit()
        state = json.loads(self.path.read_text())
        self.assertGreater(state["reserved_microusd"], 0)
        with self.assertRaises(transport.AmbiguousSubmission):
            self.submit()
        self.assertEqual(self.opener.call_count, 1)

    def test_manifest_settings_authorization_and_cost_caps_fail_before_io(self):
        for field, value in (("manifest_sha256", "f" * 64), ("settings_sha256", "f" * 64),
                             ("stage_cap_microusd", 1), ("transfer_authorized", False),
                             ("expires_at", 99), ("timeout_seconds", 0)):
            with self.subTest(field=field):
                original = deepcopy(self.envelope)
                self.envelope[field] = value
                with self.assertRaises((PermissionError, ValueError)):
                    self.submit()
                self.envelope = original
        self.key.assert_not_called()
        self.opener.assert_not_called()

    def test_actual_cost_rounds_up_with_decimal_prices(self):
        self.assertEqual(transport.usage_cost({"input_tokens": 1, "output_tokens": 1},
                         {"input": "0.01", "cached_input": "0", "output": "0.01"}), 1)

    def test_full_stage_uses_finish_readiness(self):
        self.envelope["stage"] = "full"
        self.authorization["request_sha256"] = digest(self.envelope)
        for record in self.authorization["human_authorizations"].values():
            record["subject_sha256"] = digest(self.envelope)
        self.submit()
        self.assertEqual(self.runner.call_args.args[0][-2:], ["T3.5", "--finish"])

    def authorize_changes(self):
        self.authorization["request_sha256"] = digest(self.envelope)
        for record in self.authorization["human_authorizations"].values():
            record["subject_sha256"] = digest(self.envelope)

    def test_correctly_authorized_cost_cap_rejects_before_credentials(self):
        self.envelope["stage_cap_microusd"] = 1
        self.authorize_changes()
        with self.assertRaisesRegex(PermissionError, "reservation cap"):
            self.submit()
        self.key.assert_not_called()
        self.opener.assert_not_called()

    def test_model_drift_preserves_actual_cost_and_blocks_next_submit(self):
        original = self.response

        def drift(request, timeout):
            response = original(request, timeout)
            data = json.loads(response.getvalue())
            data["model"] = "unexpected_model"
            changed = io.BytesIO(json.dumps(data).encode())
            changed.headers, changed.status = response.headers, response.status
            return changed

        self.opener.side_effect = drift
        with self.assertRaises(transport.AmbiguousSubmission):
            self.submit()
        state = json.loads(self.path.read_text())
        self.assertEqual(state["spent_microusd"], 38)
        self.assertEqual(state["reserved_microusd"], 0)
        self.assertEqual(next(iter(state["records"].values()))["status"], "incident")
        with self.assertRaises(transport.AmbiguousSubmission):
            self.submit()
        self.assertEqual(self.opener.call_count, 1)

    def test_full_project_lead_override_needs_no_manual_account_bounds(self):
        self.envelope["stage"] = "full"
        self.envelope.pop("rpm", None)
        self.envelope.pop("tpm", None)
        self.envelope.pop("chain_available_microusd", None)
        self.authorization = {
            "stage": "LAUNCH", "request_sha256": digest(self.envelope),
            "source_commit": self.envelope["source_commit"],
            "readiness_waivers": ["BL-0022"],
            "project_lead_override": {
                "principal": "rayyan", "basis": "project_lead_directive",
                "task": "T3.5", "stage": "full",
                "waived_requirements": ["manual_rpm", "manual_tpm",
                    "manual_whole_chain_bound", "rija_ho01_acknowledgment"],
            },
            "human_authorizations": {"rayyan": {
                "human": "rayyan", "stage": "LAUNCH",
                "subject_sha256": digest(self.envelope),
                "reference": "Synthetic fixture; no real human authorization",
            }},
        }
        record = self.authorization["human_authorizations"]["rayyan"]
        record["record_sha256"] = digest(record)
        self.submit()
        self.assertEqual(self.opener.call_count, 1)

    def test_project_lead_override_cannot_waive_another_blocker(self):
        self.envelope["stage"] = "full"
        self.authorization = {
            "stage": "LAUNCH", "request_sha256": digest(self.envelope),
            "source_commit": self.envelope["source_commit"],
            "readiness_waivers": ["BL-0022", "BL-0023"],
            "project_lead_override": {
                "principal": "rayyan", "basis": "project_lead_directive",
                "task": "T3.5", "stage": "full",
                "waived_requirements": ["manual_rpm", "manual_tpm",
                    "manual_whole_chain_bound", "rija_ho01_acknowledgment"],
            },
            "human_authorizations": {"rayyan": {
                "human": "rayyan", "stage": "LAUNCH",
                "subject_sha256": digest(self.envelope),
                "reference": "Synthetic fixture; no real human authorization",
            }},
        }
        record = self.authorization["human_authorizations"]["rayyan"]
        record["record_sha256"] = digest(record)
        with self.assertRaisesRegex(PermissionError, "out-of-scope"):
            self.submit()
        self.key.assert_not_called()
        self.opener.assert_not_called()

    def test_two_manual_rate_limit_fields_are_not_schema_requirements(self):
        self.envelope.pop("rpm", None)
        self.envelope.pop("tpm", None)
        self.envelope.pop("chain_available_microusd", None)
        self.submit()
        self.assertEqual(self.opener.call_count, 1)

    def test_http_error_retains_redacted_body_and_never_retries(self):
        from urllib.error import HTTPError

        self.opener.side_effect = HTTPError(
            transport.ENDPOINT, 429, "limited", {"x-request-id": "req_error",
                "Retry-After": "30", "x-ratelimit-remaining-requests": "0"},
            io.BytesIO(b'{"error":"synthetic-test-credential sk-secret123"}'))
        with self.assertRaises(transport.AmbiguousSubmission):
            self.submit()
        saved = self.path.read_text()
        self.assertNotIn("synthetic-test-credential", saved)
        self.assertNotIn("sk-secret123", saved)
        record = next(iter(json.loads(saved)["records"].values()))
        self.assertEqual(record["http_status"], 429)
        self.assertEqual(record["headers"]["x-request-id"], "req_error")
        self.assertEqual(record["headers"]["retry-after"], "30")
        with self.assertRaises(transport.AmbiguousSubmission):
            self.submit()
        self.assertEqual(self.opener.call_count, 1)

    def test_changing_ledger_path_cannot_reset_approved_stage(self):
        self.path = self.root / "different.json"
        with self.assertRaisesRegex(PermissionError, "ledger path"):
            self.submit()
        self.key.assert_not_called()
        self.opener.assert_not_called()
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
