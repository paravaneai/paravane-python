#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
# Copyright © 2023–2026 Paravane Labs
# SPDX-License-Identifier: MIT

from io import BytesIO

import pytest
import requests

from paravane import APIConnectionError, APIError, ParavaneClient, QuotaExceededError


class FakeResponse:
    def __init__(self, status_code: int, payload=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.headers = {}
        self.content = b"{}"
        self.text = "{}"

    def json(self):
        return self._payload


class SequenceSession:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def request(self, *args, **kwargs):
        outcome = self.outcomes[self.calls]
        self.calls += 1
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.mark.parametrize(
    "status_code,location",
    [
        (300, None),
        (301, "/new-path"),
        (302, "https://other.example.test/next"),
        (303, "https://api.example.test/next"),
        (304, None),
        (307, "http://api.example.test/next"),
        (308, "https://other.example.test/next"),
        (399, None),
    ],
)
def test_3xx_is_never_followed_retried_or_decoded(monkeypatch, status_code, location):
    # Exercise Requests' redirect handling, replacing only the network transport.
    sent = []

    def send(adapter, request, **kwargs):
        sent.append(request.url)
        assert len(sent) == 1, "Unexpected follow-up request"
        response = requests.Response()
        response.request = request
        response.url = request.url
        response.status_code = status_code
        response.headers["X-Request-Id"] = "req_123"
        if location:
            response.headers["Location"] = location
        response.raw = BytesIO(b'{"decision":"allow","message":"private body"}')
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    with requests.Session() as session:
        session.trust_env = False
        client = ParavaneClient(
            api_key="pvn_test_key",
            base_url="https://api.example.test",
            max_network_retries=2,
            session=session,
        )
        with pytest.raises(APIError) as exc_info:
            client.smtprs.analyze("person@example.com", idempotency_key="signup-123")

    assert sent == ["https://api.example.test/v1/analyse"]
    error = exc_info.value
    assert error.status_code == status_code
    assert error.code == "unexpected_redirect"
    assert error.request_id == "req_123"
    assert error.response is None
    assert "private body" not in str(error)
    if location:
        assert location not in str(error)


def test_billable_post_is_not_retried_without_idempotency_key():
    session = SequenceSession(
        [requests.ConnectionError("connection lost"), FakeResponse(200, {"decision": "allow"})]
    )
    client = ParavaneClient(
        api_key="pvn_test_key",
        base_url="https://api.example.test",
        max_network_retries=2,
        session=session,
    )

    with pytest.raises(APIConnectionError):
        client.smtprs.analyze("person@example.com")

    assert session.calls == 1


@pytest.mark.parametrize("status_code", [429, 503])
def test_billable_post_is_retried_with_idempotency_key(monkeypatch, status_code):
    monkeypatch.setattr("paravane.http.time.sleep", lambda _: None)
    session = SequenceSession(
        [
            FakeResponse(status_code, {"error": "temporary"}),
            FakeResponse(200, {"decision": "allow"}),
        ]
    )
    client = ParavaneClient(
        api_key="pvn_test_key",
        base_url="https://api.example.test",
        max_network_retries=2,
        session=session,
    )

    result = client.smtprs.analyze("person@example.com", idempotency_key="signup-123")

    assert result.decision == "allow"
    assert session.calls == 2


def test_exhausted_large_previews_raise_quota_error_without_retry():
    detail = {
        "error": "large_preview_limit_exceeded",
        "message": "All five Large previews for this month are in use.",
        "limit": 5,
        "remaining": 0,
        "reset_at": "2027-01-01T00:00:00Z",
    }
    session = SequenceSession([FakeResponse(429, {"detail": detail})])
    client = ParavaneClient(api_key="pvn_test_key", max_network_retries=2, session=session)

    with pytest.raises(QuotaExceededError) as exc_info:
        client.smtprs.analyze(
            "person@example.com",
            profile="quick",
            extra_params={"large_preview": True},
            idempotency_key="preview-123",
        )

    assert session.calls == 1
    assert exc_info.value.status_code == 429
    assert exc_info.value.code == "large_preview_limit_exceeded"
    assert exc_info.value.response["detail"] == detail


def test_billable_post_5xx_is_returned_without_unsafe_retry():
    session = SequenceSession(
        [FakeResponse(503, {"error": "temporary"}), FakeResponse(200, {"decision": "allow"})]
    )
    client = ParavaneClient(
        api_key="pvn_test_key",
        base_url="https://api.example.test",
        max_network_retries=2,
        session=session,
    )

    with pytest.raises(APIError) as exc_info:
        client.smtprs.analyze("person@example.com")

    assert exc_info.value.status_code == 503
    assert session.calls == 1
