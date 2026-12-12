"""Keys, sign, verify, hash. ed25519 via pynacl; keys derived from the run seed."""
import hashlib
import json

from nacl.exceptions import BadSignatureError
from nacl.public import Box
from nacl.signing import SigningKey, VerifyKey


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def make_keypair(seed, node_id: str):
    """Return (signing_key, public_key_hex), deterministic in (seed, node_id)."""
    raw = hashlib.sha256(f"{seed}:key:{node_id}".encode()).digest()
    sk = SigningKey(raw)
    return sk, sk.verify_key.encode().hex()


def sign(sk: SigningKey, message: str) -> str:
    return sk.sign(message.encode()).signature.hex()


def verify(pk_hex: str, message: str, sig_hex: str) -> bool:
    try:
        VerifyKey(bytes.fromhex(pk_hex)).verify(message.encode(), bytes.fromhex(sig_hex))
        return True
    except (BadSignatureError, ValueError):
        return False


def link_box(sk: SigningKey, peer_pk_hex: str) -> Box:
    """Shared box for one pair of neighbours (ed25519 identity keys converted to curve25519)."""
    peer = VerifyKey(bytes.fromhex(peer_pk_hex)).to_curve25519_public_key()
    return Box(sk.to_curve25519_private_key(), peer)


def link_seal(box: Box, text: str, counter: int) -> str:
    """Encrypt one transfer. The nonce is the transfer counter, so runs stay deterministic."""
    return box.encrypt(text.encode(), counter.to_bytes(24, "big")).ciphertext.hex()


def link_open(box: Box, cipher_hex: str, counter: int):
    """Decrypt, or None if the ciphertext was not made for this pair (or was altered)."""
    try:
        return box.decrypt(bytes.fromhex(cipher_hex), counter.to_bytes(24, "big")).decode()
    except Exception:
        return None
