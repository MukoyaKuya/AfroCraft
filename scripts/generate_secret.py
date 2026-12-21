#!/usr/bin/env python3
"""Generate a secure Django SECRET_KEY or other random tokens."""
import secrets

if __name__ == "__main__":
    print(secrets.token_hex(50))
