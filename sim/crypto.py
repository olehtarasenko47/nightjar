"""Keys, sign, verify, hash. ed25519 via pynacl; keys derived from the run seed."""
import hashlib
import json

from nacl.exceptions import BadSignatureError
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
