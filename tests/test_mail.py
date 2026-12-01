"""IMAP mailbox helper reads Max mail from a user-owned inbox."""

from __future__ import annotations

import imaplib
import importlib.util
import ssl
import sys
import unittest
from email.mime.text import MIMEText
from pathlib import Path
from unittest.mock import patch

_ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "telia_play"
_PACKAGE = "telia_play_mail_pkg"
if _PACKAGE not in sys.modules:
    pkg = type(sys)("pkg")
    pkg.__path__ = [str(_ROOT)]
    pkg.__package__ = _PACKAGE
    sys.modules[_PACKAGE] = pkg


def _load(name: str, file_name: str):
    path = _ROOT / file_name
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_load(f"{_PACKAGE}.const", "const.py")
mail = _load(f"{_PACKAGE}.mail", "mail.py")

MailError = mail.MailError
KIND_AUTH = mail.KIND_AUTH
fetch_recent_messages = mail.fetch_recent_messages
probe_imap = mail.probe_imap
is_local_mail_host = mail.is_local_mail_host
normalize_imap_password = mail.normalize_imap_password
wants_implicit_ssl = mail.wants_implicit_ssl
mailbox_settings = mail.mailbox_settings


def _raw_message(sender: str, subject: str, body: str) -> bytes:
    message = MIMEText(body, "plain", "utf-8")
    message["From"] = sender
    message["Subject"] = subject
    return message.as_bytes()


class FakeIMAP:
    def __init__(self, *_args, **_kwargs) -> None:
        self.logged_in = False
        self.selected = None
        self.logged_out = False
        self.password = "app-password"
        self.messages = {
            "11": _raw_message(
                "HBO Max <noreply@email.max.com>",
                "Your Max verification code",
                "Your one-time code is 847291",
            )
        }

    def login(self, username: str, password: str) -> None:
        if password != self.password:
            raise imaplib.IMAP4.error(b"LOGIN failed")
        self.logged_in = True

    def select(self, folder: str, readonly: bool = False):
        self.selected = (folder, readonly)
        return "OK", [b"1"]

    def uid(self, command: str, *args):
        if command == "SEARCH":
            return "OK", [b"11"]
        if command == "FETCH":
            uid = str(args[0])
            raw = self.messages.get(uid)
            if raw is None:
                return "OK", [None]
            return "OK", [(b"11 (BODY[] {n}", raw, b")")]
        raise imaplib.IMAP4.error(b"unknown")

    def logout(self):
        self.logged_out = True
        return "BYE", []


class MailHelperTests(unittest.TestCase):
    def test_probe_requires_credentials(self) -> None:
        with self.assertRaises(MailError):
            probe_imap("imap.gmail.com", 993, "", "")

    def test_probe_rejects_bad_password(self) -> None:
        fake = FakeIMAP()

        def _factory(*args, **kwargs):
            return fake

        with patch.object(mail.imaplib, "IMAP4_SSL", _factory):
            with self.assertRaises(MailError):
                probe_imap("imap.gmail.com", 993, "me@example.com", "wrong")

    def test_fetch_max_message(self) -> None:
        fake = FakeIMAP()

        def _factory(*args, **kwargs):
            return fake

        with patch.object(mail.imaplib, "IMAP4_SSL", _factory):
            messages = fetch_recent_messages(
                "imap.gmail.com",
                993,
                "me@example.com",
                "app-password",
            )
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0].uid, "11")
        self.assertIn("max.com", messages[0].sender.lower())
        self.assertIn("847291", messages[0].body)
        self.assertTrue(fake.logged_out)
        self.assertEqual(fake.selected, ("INBOX", True))

    def test_local_port_143_skips_ssl(self) -> None:
        ssl_calls: list[bool] = []

        class _Plain(FakeIMAP):
            error = imaplib.IMAP4.error

            def __init__(self, *_args, **_kwargs) -> None:
                super().__init__()
                self.password = "secret"

            def capability(self):
                return "OK", [b"IMAP4rev1"]

        def _ssl(*_args, **_kwargs):
            ssl_calls.append(True)
            raise AssertionError("port 143 must not use SSL")

        with (
            patch.object(mail.imaplib, "IMAP4_SSL", _ssl),
            patch.object(mail.imaplib, "IMAP4", _Plain),
        ):
            probe_imap("127.0.0.1", 143, "mailbox", "secret")
        self.assertEqual(ssl_calls, [])

    def test_local_self_signed_is_retried(self) -> None:
        fake = FakeIMAP()
        fake.password = "secret"
        calls = {"n": 0}

        def _ssl(*_args, **_kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                raise ssl.SSLCertVerificationError("certificate verify failed")
            return fake

        with patch.object(mail.imaplib, "IMAP4_SSL", _ssl):
            probe_imap("127.0.0.1", 993, "mailbox", "secret")
        self.assertGreaterEqual(calls["n"], 2)
        self.assertTrue(fake.logged_in)

    def test_mailbox_settings_for_local_server(self) -> None:
        parsed = mailbox_settings(
            {
                "imap_host": "127.0.0.1",
                "imap_username": "mailbox",
                "imap_password": "secret",
            }
        )
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed["port"], 143)
        self.assertEqual(parsed["username"], "mailbox")
        self.assertNotIn("secret", str(parsed["host"]))

    def test_mailbox_settings_requires_host_and_password(self) -> None:
        self.assertIsNone(
            mailbox_settings({"imap_username": "mailbox", "imap_password": "secret"})
        )
        self.assertIsNone(
            mailbox_settings({"imap_host": "127.0.0.1", "imap_username": "mailbox"})
        )

    def test_local_host_and_ports(self) -> None:
        self.assertTrue(is_local_mail_host("127.0.0.1"))
        self.assertTrue(is_local_mail_host("192.168.1.20"))
        self.assertFalse(is_local_mail_host("imap.gmail.com"))
        self.assertFalse(wants_implicit_ssl(143))
        self.assertTrue(wants_implicit_ssl(993))
        self.assertEqual(
            normalize_imap_password("abcd efgh ijkl mnop", host="imap.gmail.com"),
            "abcdefghijklmnop",
        )


if __name__ == "__main__":
    unittest.main()
