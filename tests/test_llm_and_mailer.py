import json
import smtplib
from types import SimpleNamespace

import pytest

from jobagent.config import ConfigError
from jobagent.fetch import Job
from jobagent.llm import ScreenResult, parse_json_array, screen_with_llm
from jobagent.mailer import MailError, send_email, smtp_settings
from jobagent.matcher import MatchResult
from jobagent.providers import LLMError, OpenAICompatProvider, build_provider


class FakeProvider:
    name = "fake"
    model = "fake-model"

    def __init__(self, reply: str):
        self.reply = reply
        self.calls = 0

    def complete(self, system, user, max_tokens=1500):
        self.calls += 1
        if self.reply == "RAISE":
            raise LLMError("boom")
        return self.reply


def _jobs(n=2):
    return [Job(title=f"DevOps Engineer {i}", company="Acme", location="Pune", url=f"https://a.test/{i}",
                source="greenhouse:acme", description="AWS EKS") for i in range(n)]


def test_parse_json_array_tolerates_prose_around_json():
    assert parse_json_array('Here you go: [{"id": "a", "score": 7}] thanks') == [{"id": "a", "score": 7}]
    with pytest.raises(ValueError):
        parse_json_array("no json here")


def test_llm_scores_are_used_and_clamped():
    jobs = _jobs(2)
    reply = json.dumps([{"id": jobs[0].job_id, "score": 14, "reasons": ["fit"], "gaps": []},
                        {"id": jobs[1].job_id, "score": "x"}])
    results, warnings = screen_with_llm(jobs, {}, FakeProvider(reply), batch_size=5, retries=0)
    assert results[jobs[0].job_id].score == 10.0 and results[jobs[0].job_id].method == "llm"
    assert jobs[1].job_id not in results and not warnings


def test_failed_llm_falls_back_to_deterministic():
    jobs = _jobs(2)
    fb = lambda j: ScreenResult(6.5, ["fallback"], [], "deterministic-fallback")  # noqa: E731
    results, warnings = screen_with_llm(jobs, {}, FakeProvider("RAISE"), batch_size=5, retries=1, fallback=fb)
    assert all(r.method == "deterministic-fallback" for r in results.values()) and len(results) == 2
    assert warnings


def test_build_provider_none_without_keys():
    assert build_provider({}) is None


def test_build_provider_requires_key_when_named():
    with pytest.raises(LLMError):
        build_provider({"LLM_PROVIDER": "anthropic"})


def test_openai_compat_retries_429_with_retry_after(monkeypatch):
    responses = [
        SimpleNamespace(status_code=429, headers={"Retry-After": "4"}, text="slow down"),
        SimpleNamespace(status_code=200, headers={}, text="", json=lambda: {
            "choices": [{"message": {"content": "ok"}}]
        }),
    ]
    sleeps = []
    monkeypatch.setattr("jobagent.providers.requests.post", lambda *args, **kwargs: responses.pop(0))
    monkeypatch.setattr("jobagent.providers.time.sleep", sleeps.append)

    provider = OpenAICompatProvider(
        "openai",
        "https://api.test/v1",
        "key",
        "model",
        timeout=10,
        max_retries=1,
        retry_base_seconds=2,
        retry_max_seconds=30,
    )

    assert provider.complete("system", "user") == "ok"
    assert sleeps == [4]


def test_smtp_settings_reports_missing_values():
    with pytest.raises(ConfigError) as err:
        smtp_settings({"SMTP_HOST": "smtp.gmail.com"})
    assert "SMTP_USER" in str(err.value) and "SMTP_PASS" in str(err.value)


class FakeSMTP:
    sent = []

    def __init__(self, host, port, timeout=None, **_):
        self.host, self.port = host, port

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def ehlo(self):
        pass

    def starttls(self, context=None):
        pass

    def login(self, user, password):
        if password == "bad":
            raise smtplib.SMTPAuthenticationError(535, b"auth failed")
        FakeSMTP.login_user = user

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


def test_send_email_uses_starttls_and_sends(monkeypatch):
    monkeypatch.setattr("smtplib.SMTP", FakeSMTP)
    FakeSMTP.sent = []
    env = {"SMTP_HOST": "smtp.gmail.com", "SMTP_PORT": "587", "SMTP_USER": "me@gmail.com",
           "SMTP_PASS": "good", "MAIL_TO": "me@gmail.com"}
    to = send_email(env, "subject", "<p>hi</p>", "hi", attachments=[("test.csv", b"csv data")])
    assert to == "me@gmail.com" and len(FakeSMTP.sent) == 1
    assert FakeSMTP.sent[0]["Subject"] == "subject"
    assert FakeSMTP.sent[0].get_payload()[1].get_filename() == "test.csv"
    assert FakeSMTP.sent[0].get_payload()[1].get_content() == b"csv data"


def test_send_email_error_does_not_leak_password(monkeypatch):
    monkeypatch.setattr("smtplib.SMTP", FakeSMTP)
    env = {"SMTP_HOST": "smtp.gmail.com", "SMTP_PORT": "587", "SMTP_USER": "me@gmail.com",
           "SMTP_PASS": "bad", "MAIL_TO": "me@gmail.com"}
    with pytest.raises(MailError) as err:
        send_email(env, "s", "<p>x</p>", "x")
    assert "SMTP send failed" in str(err.value)
    assert "SMTPAuthenticationError" in str(err.value)
    assert "SMTP_PASS" not in str(err.value) and "=bad" not in str(err.value)
