import ssl

import pytest

from pharmamatch.workers.celery_app import DEFAULT_BROKER_URL, create_celery_app


def test_broker_authenticates_server_for_consumers_and_publishers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BROKER_CA_PEM", "synthetic-ca")
    url = "rediss://:synthetic@broker.example.invalid:6378/0"
    monkeypatch.setenv("CELERY_BROKER_URL", url)
    app = create_celery_app()
    for connection in (app.connection_for_read(), app.connection_for_write()):
        assert connection.ssl["ssl_cert_reqs"] == ssl.CERT_REQUIRED
        assert connection.ssl["ssl_check_hostname"] is True
        assert connection.ssl["ssl_ca_data"] == "synthetic-ca"
    for bad in (
        DEFAULT_BROKER_URL,
        url + "?ssl_cert_reqs=none",
        url + ";redis://broker:6379/0",
        "rediss://broker.example.invalid/0",
    ):
        monkeypatch.setenv("CELERY_BROKER_URL", bad)
        with pytest.raises(ValueError, match="broker configuration"):
            create_celery_app()


def test_plaintext_broker_is_local_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BROKER_CA_PEM", raising=False)
    monkeypatch.delenv("CELERY_BROKER_URL", raising=False)
    assert not create_celery_app().connection_for_read().ssl
    with pytest.raises(ValueError, match="broker configuration"):
        create_celery_app("redis://broker.example.invalid:6379/0")
