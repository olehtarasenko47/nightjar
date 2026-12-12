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


def test_link_tech_labels():
    eng = Engine(7, True)
    eng.step(60)
    techs = {}
    for l in eng.links():
        techs.setdefault((l["kind"], l["tech"]), []).append((l["a"], l["b"]))
    assert ("backbone", "LoRa") in techs
    assert ("radio", "BLE / Wi-Fi Direct") in techs
    assert all(a[0] in "ABC" and b[0] in "ABC" and a[0] == b[0]
               for a, b in techs[("radio", "BLE / Wi-Fi Direct")])
    for l in eng.links():
        if l["kind"] == "radio" and ("K1" in (l["a"], l["b"]) or "K2" in (l["a"], l["b"])):
            assert l["tech"] == "sneakernet"
    assert {tuple(sorted((l["a"], l["b"]))) for l in eng.links() if l["kind"] == "backbone"} == \
        {("A1", "HQ"), ("B1", "HQ"), ("C1", "HQ")}


def test_nothing_readable_is_in_flight():
    eng = Engine(7, True)
    seen = 0
    for _ in range(40):
        eng.step(1)
        for pkt, sealed, n in eng.inflight:
            seen += 1
            assert "CONVOY" not in sealed and "REPORT" not in sealed and "author" not in sealed
    assert seen


def test_encryption_does_not_change_outcomes():
    """The same seed still gives the same story as before link encryption existed."""
    from sim.engine import SimPair
    p = SimPair(7, autoplay=True)
    p.step(540)
    m = p.on.metrics()
    assert m["ejected"] == ["A3", "B2", "C3"] and m["accuracy_total"] >= 0.9
