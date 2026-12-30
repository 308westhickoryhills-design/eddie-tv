"""Smoke-test the real client against an isolated loopback ADB test double."""

import concurrent.futures
import socket
import ssl
import struct
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch
from transport import link


def recv(s, n):
    data = bytearray()
    while len(data) < n:
        chunk = s.recv(n - len(data))
        if not chunk:
            raise EOFError()
        data.extend(chunk)
    return bytes(data)


def read(s):
    label, a, b, n, _, _ = struct.unpack("<4s5I", recv(s, 24))
    return label, a, b, recv(s, n)


def send(s, label, a, b, data=b""):
    s.sendall(
        struct.pack(
            "<4s5I",
            label,
            a,
            b,
            len(data),
            sum(data),
            int.from_bytes(label, "little") ^ 0xFFFFFFFF,
        )
        + data
    )


def emulate(listener, ctx):
    with listener.accept()[0] as s:
        s.settimeout(5)
        assert read(s)[0] == b"CNXN"
        send(s, b"STLS", 0x01000000, 0)
        assert read(s)[0] == b"STLS"
        with ctx.wrap_socket(s, server_side=True) as tls:
            assert tls.version() == "TLSv1.3"
            send(tls, b"CNXN", 0x01000000, 4096, b"device::fixture\x00")
            label, session, _, data = read(tls)
            assert (
                label == b"OPEN"
                and data.rstrip(b"\0").decode() == "shell:" + link.IDENTIFY
            )
            send(tls, b"OKAY", 1, session)
            send(tls, b"WRTE", 1, session, b"MiTV-AFMU0\ntwilight\n0\nfixture\n")
            assert read(tls)[0] == b"OKAY"
            send(tls, b"CLSE", 1, session)
            assert read(tls)[0] == b"CLSE"


with tempfile.TemporaryDirectory() as d, socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(6)
    pem = Path(d) / "srv.pem"
    serverkey = Path(d) / "server.key"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-nodes",
            "-newkey",
            "rsa:2048",
            "-keyout",
            str(serverkey),
            "-out",
            str(pem),
            "-subj",
            "/CN=localhost",
            "-days",
            "1",
        ],
        check=True,
        stderr=subprocess.DEVNULL,
    )
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(pem, serverkey)
    key = Path(d) / "client"
    link.keygen(str(key))
    with (
        concurrent.futures.ThreadPoolExecutor() as pool,
    ):
        future = pool.submit(emulate, listener, ctx)
        client = link.connect(listener.getsockname()[1], key.read_bytes(), "127.0.0.1")
        try:
            assert link.run(client, link.IDENTIFY).endswith("fixture")
        finally:
            client.close()
        future.result()
print("Real ADB client over loopback TLS 1.3 with simulated adbd passed")
