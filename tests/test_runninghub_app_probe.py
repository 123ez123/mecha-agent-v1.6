"""Offline checks for paid-task deduplication and credential redaction."""
import json

import pytest

from scripts import runninghub_app_probe as probe


class NoNetwork:
    def post(self, *args, **kwargs):
        pytest.fail('Guard should prevent any network request')


def test_existing_submission_never_resubmits(tmp_path, monkeypatch):
    monkeypatch.setattr(probe, 'OUT', tmp_path)
    (tmp_path / 'submission_attempt.json').write_text('{}')
    with pytest.raises(RuntimeError, match='already attempted'):
        probe.submit(NoNetwork(), 'test-secret')


@pytest.mark.parametrize('response', [
    {'code': 0, 'data': {'taskId': 'accepted'}},
    {'code': 813, 'data': None},
    {'code': 421, 'data': {'taskId': 'uncertain'}},
])
def test_accepted_or_uncertain_response_blocks_retry(tmp_path, monkeypatch, response):
    monkeypatch.setattr(probe, 'OUT', tmp_path)
    (tmp_path / 'submission_response.json').write_text(json.dumps(response))
    with pytest.raises(RuntimeError, match='confirmed rejection'):
        probe.retry_default_instance(NoNetwork(), 'test-secret')


def test_default_probe_cannot_repeat(tmp_path, monkeypatch):
    monkeypatch.setattr(probe, 'OUT', tmp_path)
    (tmp_path / 'submission_response.json').write_text('{"code":421,"data":null}')
    (tmp_path / 'default_instance_attempt.json').write_text('{}')
    with pytest.raises(RuntimeError, match='already attempted'):
        probe.retry_default_instance(NoNetwork(), 'test-secret')


def test_saved_requests_redact_key(tmp_path, monkeypatch):
    monkeypatch.setattr(probe, 'OUT', tmp_path)
    probe.save('request.json', {'apiKey': 'test-secret', 'nested': ['test-secret']}, 'test-secret')
    raw = (tmp_path / 'request.json').read_text(encoding='utf-8')
    assert 'test-secret' not in raw
    assert json.loads(raw)['apiKey'] == '[REDACTED]'
