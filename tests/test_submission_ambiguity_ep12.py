import pytest
from mecha_tools import video_channels as V


@pytest.mark.parametrize('response', [{}, {'gen_status': 'success'}, {'gen_status': 'processing'}])
def test_jimeng_missing_id_is_uncertain(monkeypatch, tmp_path, response):
    monkeypatch.setattr(V, 'cli_json', lambda command: response)
    with pytest.raises(V.VideoError, match='uncertain'):
        V.submit_remote({'provider': 'jimeng', 'command': []}, tmp_path)


@pytest.mark.parametrize('response,rejected', [({'code': 0, 'data': {}}, False), ({}, False), ({'code': 421, 'msg': 'rejected'}, True)])
def test_app_missing_id_requires_explicit_rejection(monkeypatch, tmp_path, response, rejected):
    class Response:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return response
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, *args, **kwargs): return Response()
    monkeypatch.setattr(V, 'runninghub_key', lambda: 'offline-test-key')
    monkeypatch.setattr(V.httpx, 'Client', Client)
    prepared = {'provider': 'runninghub', 'request': {}, 'bindings': []}
    with pytest.raises(V.RejectedError if rejected else V.VideoError, match='rejected' if rejected else 'uncertain'):
        V.submit_remote(prepared, tmp_path)
