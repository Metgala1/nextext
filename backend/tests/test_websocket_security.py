from app.websockets.security import is_allowed_websocket_origin


def test_allows_localhost_origin():
    assert is_allowed_websocket_origin("http://localhost:3000") is True


def test_allows_loopback_origin():
    assert is_allowed_websocket_origin("http://127.0.0.1:3000") is True


def test_rejects_untrusted_origin():
    assert is_allowed_websocket_origin("http://malicious-site.com") is False


def test_rejects_missing_origin():
    assert is_allowed_websocket_origin(None) is False


def test_rejects_origin_with_extra_path():
    assert is_allowed_websocket_origin("http://localhost:3000/evil") is False