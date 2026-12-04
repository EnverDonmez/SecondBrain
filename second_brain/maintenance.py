"""Offline credential maintenance. No process termination or credential output."""

import base64
import hashlib
import json
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .service import instance_id, service_lock
from .vault import Vault, write_private


def rotate_owner(root, rollback_id=None):
    root = Path(root).resolve()
    with service_lock(root):
        path = root / "owner.token"
        if not path.is_file() or path.stat().st_size > 4096:
            raise ValueError("Owner credential unavailable")
        cipher = AESGCM(Vault(root).key)
        aad = ("SecondBrainOwnerRotation-v1:" + instance_id(root)).encode()
        directory = root / "upgrade-backups"
        directory.mkdir(exist_ok=True)
        if rollback_id is not None:
            if len(rollback_id) != 32 or any(c not in "0123456789abcdef" for c in rollback_id):
                raise ValueError("Invalid rotation id")
            encrypted = (directory / ("owner-rotation-" + rollback_id + ".enc")).read_bytes()
            payload = json.loads(cipher.decrypt(encrypted[:12], encrypted[12:], aad))
            if hashlib.sha256(path.read_bytes()).hexdigest() != payload["replacement_sha256"]:
                raise ValueError("Credential changed since rotation; rollback refused")
            write_private(path, base64.b64decode(payload["previous"]))
            return {"rotation_id": rollback_id, "rolled_back": True, "client_tokens_changed": False}
        old = path.read_bytes()
        replacement = secrets.token_urlsafe(48).encode("ascii")
        identity, nonce = secrets.token_hex(16), secrets.token_bytes(12)
        payload = json.dumps(
            {
                "previous": base64.b64encode(old).decode(),
                "replacement_sha256": hashlib.sha256(replacement).hexdigest(),
            }
        ).encode()
        encrypted = nonce + cipher.encrypt(nonce, payload, aad)
        backup = directory / ("owner-rotation-" + identity + ".enc")
        write_private(backup, encrypted)
        # Authenticate the on-disk recovery package before replacing the credential.
        saved = backup.read_bytes()
        if cipher.decrypt(saved[:12], saved[12:], aad) != payload:
            raise ValueError("Credential recovery verification failed")
        write_private(path, replacement)
        return {
            "rotation_id": identity,
            "rotated": True,
            "recovery_verified": True,
            "client_tokens_changed": False,
            "owner_sign_in_required": True,
        }
