"""Update signing keys and signatures, in the minisign format the updater plugin verifies.

Keys and signatures are passed around base64-encoded (the whole minisign text), which
is what the updater expects in `[plugins.updater] pubkey` and in `latest.json`:

- public key: `untrusted comment: ...` + base64(`Ed` + key id + Ed25519 public key);
- secret key: base64(`Ed` `Sc` `B2` + scrypt salt and limits + the encrypted key id,
  secret key and checksum), encrypted with a password (may be empty);
- signature: `ED` (prehashed: Ed25519 over the BLAKE2b-512 of the file) + a trusted
  comment signed again with the key ("global signature").
"""

from __future__ import annotations

import base64
import hashlib
import os
import secrets
import struct
import time
from dataclasses import dataclass
from pathlib import Path

__all__ = ["SecretKey", "SignerError", "generate", "sign_file", "verify"]

_SIG_ALG = b"Ed"
_PREHASHED = b"ED"
_KDF_ALG = b"Sc"
_CHK_ALG = b"B2"
# scrypt limits written in new keys: N=2^14, r=8, p=2 (16 MiB, fast)
_OPSLIMIT = 1_048_576
_MEMLIMIT = 16_777_216


class SignerError(Exception):
    """A key or signature error reported to the user."""


def _scrypt_params(opslimit: int, memlimit: int) -> tuple[int, int, int]:
    """Libsodium's `pickparams`: (N, r, p) from the limits stored in a minisign key."""
    opslimit = max(opslimit, 32768)
    r = 8
    if opslimit < memlimit // 32:
        p = 1
        max_n = opslimit // (r * 4)
    else:
        max_n = memlimit // (r * 128)
        p = 0
    n_log2 = 1
    while n_log2 < 63 and (1 << n_log2) <= max_n // 2:
        n_log2 += 1
    if p == 0:
        max_rp = min((opslimit // 4) // (1 << n_log2), 0x3FFFFFFF)
        p = max(max_rp // r, 1)
    return 1 << n_log2, r, p


def _xor_key(password: str, salt: bytes, opslimit: int, memlimit: int) -> bytes:
    n, r, p = _scrypt_params(opslimit, memlimit)
    return hashlib.scrypt(
        password.encode(),
        salt=salt,
        n=n,
        r=r,
        p=p,
        maxmem=128 * n * r * p + 2**26,
        dklen=104,
    )


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


@dataclass(frozen=True)
class SecretKey:
    """A decrypted signing key."""

    key_id: bytes
    seed: bytes
    """The Ed25519 private key (32 bytes)."""

    @classmethod
    def load(cls, encoded: str, password: str = "") -> SecretKey:
        """From base64 (as written by `generate`), or a path to a file holding it."""
        try:
            if Path(encoded).is_file():
                encoded = Path(encoded).read_text("utf-8").strip()
        except OSError:  # not a path: the key itself
            pass
        try:
            text = base64.b64decode(encoded).decode()
            data = base64.b64decode(text.strip().splitlines()[1])
        except (ValueError, IndexError) as e:
            raise SignerError("invalid secret key") from e
        if len(data) != 158 or data[:2] != _SIG_ALG or data[4:6] != _CHK_ALG:
            raise SignerError("invalid secret key")
        salt = data[6:38]
        opslimit, memlimit = struct.unpack("<QQ", data[38:54])
        keynum_sk = data[54:]
        if data[2:4] == _KDF_ALG:
            mask = _xor_key(password, salt, opslimit, memlimit)
            keynum_sk = bytes(a ^ b for a, b in zip(keynum_sk, mask))
        key_id, sk, checksum = keynum_sk[:8], keynum_sk[8:72], keynum_sk[72:]
        if hashlib.blake2b(_SIG_ALG + key_id + sk, digest_size=32).digest() != checksum:
            raise SignerError("wrong password for the secret key")
        return cls(key_id, sk[:32])


def generate(password: str = "") -> tuple[str, str]:
    """A new key pair: (secret key, public key), both base64-encoded."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: PLC0415
        Ed25519PrivateKey,
    )

    seed = secrets.token_bytes(32)
    public = Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes_raw()
    key_id = secrets.token_bytes(8)
    sk = seed + public
    checksum = hashlib.blake2b(_SIG_ALG + key_id + sk, digest_size=32).digest()
    salt = secrets.token_bytes(32)
    mask = _xor_key(password, salt, _OPSLIMIT, _MEMLIMIT)
    encrypted = bytes(a ^ b for a, b in zip(key_id + sk + checksum, mask))
    secret = (
        _SIG_ALG
        + _KDF_ALG
        + _CHK_ALG
        + salt
        + struct.pack("<QQ", _OPSLIMIT, _MEMLIMIT)
        + encrypted
    )
    key_hex = key_id[::-1].hex().upper()
    secret_text = (
        f"untrusted comment: pytauri-next encrypted secret key\n{_b64(secret)}\n"
    )
    public_text = f"untrusted comment: minisign public key: {key_hex}\n{_b64(_SIG_ALG + key_id + public)}\n"
    return _b64(secret_text.encode()), _b64(public_text.encode())


def sign_file(path: Path, key: SecretKey) -> str:
    """Sign `path`; writes `<path>.sig` and returns the signature (base64-encoded)."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: PLC0415
        Ed25519PrivateKey,
    )

    private = Ed25519PrivateKey.from_private_bytes(key.seed)
    digest = hashlib.blake2b()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    signature = private.sign(digest.digest())
    trusted = f"timestamp:{int(time.time())}\tfile:{path.name}\tprehashed"
    global_signature = private.sign(signature + trusted.encode())
    text = (
        "untrusted comment: signature from pytauri-next secret key\n"
        f"{_b64(_PREHASHED + key.key_id + signature)}\n"
        f"trusted comment: {trusted}\n"
        f"{_b64(global_signature)}\n"
    )
    encoded = _b64(text.encode())
    Path(f"{path}.sig").write_text(encoded, "utf-8")
    return encoded


def verify(path: Path, signature: str, public_key: str) -> bool:
    """Check a signature like the updater does (used by the tests)."""
    from cryptography.exceptions import InvalidSignature  # noqa: PLC0415
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # noqa: PLC0415
        Ed25519PublicKey,
    )

    pk_data = base64.b64decode(base64.b64decode(public_key).decode().splitlines()[1])
    lines = base64.b64decode(signature).decode().splitlines()
    sig_data = base64.b64decode(lines[1])
    trusted = lines[2].removeprefix("trusted comment: ")
    if sig_data[:2] != _PREHASHED or sig_data[2:10] != pk_data[2:10]:
        return False
    public = Ed25519PublicKey.from_public_bytes(pk_data[10:])
    try:
        public.verify(sig_data[10:], hashlib.blake2b(path.read_bytes()).digest())
        public.verify(base64.b64decode(lines[3]), sig_data[10:] + trusted.encode())
    except InvalidSignature:
        return False
    return True


def secret_key_from_env() -> SecretKey | None:
    """`PYTAURI_NEXT_SIGNING_PRIVATE_KEY` (base64 or a path) and its `_PASSWORD`."""
    encoded = os.environ.get("PYTAURI_NEXT_SIGNING_PRIVATE_KEY")
    if not encoded:
        return None
    return SecretKey.load(
        encoded, os.environ.get("PYTAURI_NEXT_SIGNING_PRIVATE_KEY_PASSWORD", "")
    )
