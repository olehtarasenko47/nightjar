import json

from sim import crypto
from sim.engine import Engine


def pair(a, b):
    ska, pka = crypto.make_keypair(7, a)
    skb, pkb = crypto.make_keypair(7, b)
    return crypto.link_box(ska, pkb), crypto.link_box(skb, pka)


def test_link_roundtrip_between_neighbours():
    ab, ba = pair("A1", "A2")
    msg = json.dumps({"value": "CONVOY"})
    c = crypto.link_seal(ab, msg, 5)
    assert "CONVOY" not in c and crypto.link_open(ba, c, 5) == msg


def test_eavesdropper_and_tampering_fail():
    ab, ba = pair("A1", "A2")
    eve, _ = pair("A3", "A2")
    c = crypto.link_seal(ab, "secret", 9)
    assert crypto.link_open(eve, c, 9) is None
    assert crypto.link_open(ba, c, 10) is None                       # wrong nonce
    flipped = c[:-2] + ("00" if c[-2:] != "00" else "01")
    assert crypto.link_open(ba, flipped, 9) is None


def test_sealing_is_deterministic():
    ab, _ = pair("A1", "A2")
    assert crypto.link_seal(ab, "x", 3) == crypto.link_seal(ab, "x", 3)


def test_every_packet_in_a_run_is_encrypted_and_still_delivers():
    eng = Engine(7, True)
    flags = []
    for _ in range(120):
        eng.step(1)
        flags += [p.encrypted for p in eng.packets]
    assert flags and all(flags)
    assert eng.nodes["HQ"].store and eng.assess
