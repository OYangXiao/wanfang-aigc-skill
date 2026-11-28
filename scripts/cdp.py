import base64
import hashlib
import json
import os
import socket
import struct
import sys
import urllib.request


def find_page_ws(url_substr="jc.wanfangdata.com.cn"):
    with urllib.request.urlopen("http://127.0.0.1:9222/json/list") as resp:
        pages = json.loads(resp.read().decode("utf-8"))
    for p in pages:
        if p.get("type") == "page" and url_substr in p.get("url", ""):
            return p["webSocketDebuggerUrl"], p["url"], p["title"]
    raise RuntimeError(f"No page matching {url_substr!r} found")


class CDPClient:
    def __init__(self, ws_url):
        assert ws_url.startswith("ws://")
        rest = ws_url[5:]
        host_port, path = rest.split("/", 1)
        path = "/" + path
        host, port = host_port.split(":")
        self.sock = socket.create_connection((host, int(port)), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)
        self.extra = buf.split(b"\r\n\r\n", 1)[1]
        self.msg_id = 0

    def _recv_exact(self, n):
        chunks = []
        got = 0
        if self.extra:
            take = min(n, len(self.extra))
            chunks.append(self.extra[:take])
            self.extra = self.extra[take:]
            got += take
        while got < n:
            data = self.sock.recv(n - got)
            if not data:
                raise EOFError("WebSocket closed")
            chunks.append(data)
            got += len(data)
        return b"".join(chunks)

    def _recv_frame(self):
        while True:
            b1, b2 = self._recv_exact(2)
            fin = (b1 >> 7) & 1
            opcode = b1 & 0x0F
            masked = (b2 >> 7) & 1
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask_key = self._recv_exact(4) if masked else None
            payload = self._recv_exact(length)
            if mask_key:
                payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise EOFError("WebSocket close frame")
            if opcode == 0x9:  # ping
                self._send_frame(payload, opcode=0xA)
                continue
            if opcode == 0xA:  # pong
                continue
            if fin:
                return payload.decode("utf-8", errors="replace")
            # continuation frames
            parts = [payload]
            while True:
                b1, b2 = self._recv_exact(2)
                fin = (b1 >> 7) & 1
                length = b2 & 0x7F
                if length == 126:
                    length = struct.unpack("!H", self._recv_exact(2))[0]
                elif length == 127:
                    length = struct.unpack("!Q", self._recv_exact(8))[0]
                mask_key = self._recv_exact(4) if (b2 >> 7) & 1 else None
                p = self._recv_exact(length)
                if mask_key:
                    p = bytes(b ^ mask_key[i % 4] for i, b in enumerate(p))
                parts.append(p)
                if fin:
                    return b"".join(parts).decode("utf-8", errors="replace")

    def _send_frame(self, data_bytes, opcode=0x1):
        mask_key = os.urandom(4)
        header = bytearray()
        header.append(0x80 | opcode)
        length = len(data_bytes)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask_key)
        masked = bytes(b ^ mask_key[i % 4] for i, b in enumerate(data_bytes))
        self.sock.sendall(bytes(header) + masked)

    def call(self, method, params=None):
        self.msg_id += 1
        cid = self.msg_id
        msg = json.dumps({"id": cid, "method": method, "params": params or {}})
        self._send_frame(msg.encode("utf-8"))
        while True:
            raw = self._recv_frame()
            obj = json.loads(raw)
            if obj.get("id") == cid:
                if "error" in obj:
                    raise RuntimeError(f"CDP error {method}: {obj['error']}")
                return obj.get("result", {})

    def eval_js(self, expr):
        res = self.call(
            "Runtime.evaluate",
            {"expression": expr, "returnByValue": True, "awaitPromise": True},
        )
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def close(self):
        self.sock.close()


if __name__ == "__main__":
    ws_url, url, title = find_page_ws()
    print(f"Connected to: {title} ({url})")
    cdp = CDPClient(ws_url)
    if len(sys.argv) > 1 and sys.argv[1] == "eval":
        print(json.dumps(cdp.eval_js(sys.argv[2]), ensure_ascii=False, indent=2))
    cdp.close()
