#!/usr/bin/env python3
"""
Utility script to generate cryptographic keys:
- 32-byte hex secret key for JWT signing
- Ed25519 SSH Keypair for remote monitoring test nodes
"""
import secrets
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization


def generate_jwt_secret() -> str:
    return secrets.token_hex(32)


def generate_ssh_keypair():
    private_key = ed25519.Ed25519PrivateKey.generate()
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.OpenSSH,
        encryption_algorithm=serialization.NoEncryption()
    ).decode("utf-8")

    public_key = private_key.public_key()
    public_openssh = public_key.public_bytes(
        encoding=serialization.Encoding.OpenSSH,
        format=serialization.PublicFormat.OpenSSH
    ).decode("utf-8")

    return private_pem, public_openssh


if __name__ == "__main__":
    print("=== Generated JWT SECRET_KEY ===")
    print(generate_jwt_secret())
    print("\n=== Generated Ed25519 SSH Keypair ===")
    priv, pub = generate_ssh_keypair()
    print("--- Private Key ---")
    print(priv)
    print("--- Public Key (place in remote ~/.ssh/authorized_keys) ---")
    print(pub)
