from sim import crypto
from sim.models import Bundle, bundle_id


def test_sign_verify_roundtrip():
    sk, pk = crypto.make_keypair(7, "A1")
    sig = crypto.sign(sk, "hello")
    assert crypto.verify(pk, "hello", sig)


def test_keys_deterministic_and_distinct():
    assert crypto.make_keypair(7, "A1")[1] == crypto.make_keypair(7, "A1")[1]
    assert crypto.make_keypair(7, "A1")[1] != crypto.make_keypair(7, "A2")[1]


def test_tampered_body_fails():
    sk, pk = crypto.make_keypair(7, "A1")
    body = {"task_id": "T1", "checkpoint": "CP1", "value": "CONVOY", "grid": "x"}
    bid = bundle_id("A1", "REPORT", body, 10)
    b = Bundle(bid, "REPORT", "A1", 10, 240, body, "")
    b.sig = crypto.sign(sk, b.signed_text())
    assert crypto.verify(pk, b.signed_text(), b.sig)
    b.body["value"] = "CLEAR"
    assert not crypto.verify(pk, b.signed_text(), b.sig)


def test_wrong_key_and_garbage_sig_fail():
    sk, pk = crypto.make_keypair(7, "A1")
    _, pk2 = crypto.make_keypair(7, "A2")
    sig = crypto.sign(sk, "m")
    assert not crypto.verify(pk2, "m", sig)
    assert not crypto.verify(pk, "m", "zz")
