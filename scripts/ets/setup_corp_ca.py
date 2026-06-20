# -*- coding: utf-8 -*-
"""Secure fix for the FortiGate SSL-inspection TLS block (see memory: fortigate-tls-blocks-python-https).

Extracts the CA cert(s) the FortiGate presents in the TLS handshake, builds a CA bundle
(certifi roots + the corporate CA), and tests an HTTPS request with verification STILL ON.
Prints each CA's subject + SHA-256 fingerprint so the user can confirm it's their firewall.
Bundle is written OUTSIDE the repo (~/.certs) and never committed.
"""
from __future__ import annotations
import subprocess, re, os, ssl, hashlib
from pathlib import Path

import certifi
from cryptography import x509
from cryptography.hazmat.backends import default_backend

OPENSSL = Path(r"C:\Users\user\.conda\envs\carbonBalance\Library\bin\openssl.exe")
HOST = "dapi.kakao.com"
BUNDLE = Path(os.path.expanduser("~/.certs/corp_ca_bundle.pem"))
TEST_HOSTS = ["dapi.kakao.com"]


def get_chain_pems(host: str) -> list[str]:
    p = subprocess.run([str(OPENSSL), "s_client", "-connect", f"{host}:443",
                        "-servername", host, "-showcerts"],
                       input=b"", capture_output=True, timeout=25)
    out = p.stdout.decode("utf-8", errors="replace")
    return re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", out, re.S)


def fp(pem: str) -> tuple[str, str, str]:
    c = x509.load_pem_x509_certificate(pem.encode(), default_backend())
    sha = hashlib.sha256(c.public_bytes(serialization_encoding())).hexdigest()
    return c.subject.rfc4514_string(), c.issuer.rfc4514_string(), ":".join(sha[i:i+2] for i in range(0, len(sha), 2)).upper()


def serialization_encoding():
    from cryptography.hazmat.primitives.serialization import Encoding
    return Encoding.DER


def main():
    pems = get_chain_pems(HOST)
    print(f"certs presented in chain: {len(pems)}")
    if len(pems) < 2:
        print("!! FortiGate did not include its CA in the chain — cannot self-serve. "
              "Need the Fortinet CA from IT, or use verify=False (user-authorized).")
        return

    # leaf = pems[0]; CA(s) = the rest
    cas = pems[1:]
    print("\n--- CA cert(s) extracted (CONFIRM these are your corporate FortiGate) ---")
    for i, pem in enumerate(cas):
        subj, iss, sha = fp(pem)
        print(f"[CA {i}] subject: {subj}")
        print(f"        issuer : {iss}")
        print(f"        SHA-256: {sha}")

    # build bundle = certifi + extracted CAs
    BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    bundle = Path(certifi.where()).read_text(encoding="utf-8")
    bundle += "\n" + "\n".join(p.strip() + "\n" for p in cas)
    BUNDLE.write_text(bundle, encoding="utf-8")
    print(f"\nwrote bundle: {BUNDLE}  (certifi + {len(cas)} corp CA)")

    # TEST with verification ON
    import requests
    os.environ["REQUESTS_CA_BUNDLE"] = str(BUNDLE)
    ok = True
    for h in TEST_HOSTS:
        try:
            r = requests.get(f"https://{h}/v2/local/search/keyword.json",
                             headers={"Authorization": f"KakaoAK {os.environ.get('KAKAO_API_KEY','')}"},
                             params={"query": "포스코 포항제철소", "size": 1},
                             timeout=10, verify=str(BUNDLE))
            print(f"\n[TEST {h}] status={r.status_code} (verification ON)  "
                  f"docs={len(r.json().get('documents', []))}")
        except Exception as e:
            ok = False
            print(f"\n[TEST {h}] FAILED: {type(e).__name__}: {str(e)[:160]}")
    if ok:
        print("\nSUCCESS — set REQUESTS_CA_BUNDLE/SSL_CERT_FILE (User env) to the bundle to make it permanent.")


if __name__ == "__main__":
    main()
