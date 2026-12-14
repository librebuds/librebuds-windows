"""Read-only probe of HUAWEI FreeBuds earbuds over RFCOMM from Windows.

Sends only the read requests LibreBuds itself sends (no writes) and prints every frame received.
Usage: python huawei_probe.py [--handler-reads] <MAC> <port> [<port> ...]
--handler-reads sends the requests shaped as the Windows handlers send them instead.
"""
import json
import socket
import sys
import threading
import time


def crc16_xmodem(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def tlv(t, *vals, declared=None):
    v = bytes(x & 0xFF for x in vals)
    return bytes([t, len(v) if declared is None else declared]) + v


def packet(svc, cmd, *tlvs):
    return bytes([svc, cmd]) + b"".join(tlvs)


def read(svc, cmd, *types):
    return packet(svc, cmd, *(tlv(t) for t in types))


def frame(payload: bytes) -> bytes:
    n = len(payload) + 1
    body = bytes([0x5A, n >> 8, n & 0xFF, 0]) + payload
    c = crc16_xmodem(body)
    return body + bytes([c >> 8, c & 0xFF])


def hexs(b: bytes) -> str:
    return " ".join(f"{x:02X}" for x in b)


ABILITY_QUERY = [(0x0A, 0), (0x02, 0), (0x03, 0), (0x04, 0), (0x09, 0), (0x0B, 0), (0x0E, 0), (0x12, 0),
                 (0x21, None), (0x11, None), (0x07, 0), (0x14, 1), (0x16, 0), (0x15, 0), (0x19, 0), (0x25, 0),
                 (0x29, 0), (0x2A, None), (0x2B, None), (0x36, 0)]

REQUESTS = [
    ("deviceInfo", read(0x01, 0x07, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 15, 24, 27)),
    ("battery", read(0x01, 0x08, 1, 2, 3)),
    ("anc", read(0x2B, 0x2A, 1)),
    ("wear", read(0x2B, 0x11, 1)),
    ("equalizer", read(0x2B, 0x4A, 2)),
    ("equalizerExtended", packet(0x2B, 0xA8, tlv(1, declared=1))),
    ("doubleTap", read(0x01, 0x20, 1, 2, 4)),
    ("tripleTap", read(0x01, 0x26, 1, 2, 4)),
    ("longPress", read(0x2B, 0x17, 1, 2, 4)),
    ("noiseCycle", read(0x2B, 0x19, 1, 2)),
    ("swipe", read(0x2B, 0x1F, 1, 2)),
    ("multipoint", read(0x2B, 0x2F, 1)),
    ("lowLatency", read(0x2B, 0x6C, 2)),
    ("lowLatencyProbe", read(0x2B, 0x6C, 3)),
    ("soundQuality", read(0x2B, 0xA3, 1)),
    ("language", read(0x0C, 0x02, 1, 2, 3)),
    ("featureAbilities", packet(0x2B, 0xB3, tlv(1, 1), *(tlv(t) if v is None else tlv(t, v) for t, v in ABILITY_QUERY))),
    ("restReminder", read(0x2B, 0x61, 1)),
    ("hdCall", packet(0x2B, 0x46, tlv(1, declared=1))),
    ("pickupMode", packet(0x2B, 0x42, tlv(1, declared=1))),
    ("feature.adaptiveVolume", packet(0x2B, 0xB4, tlv(1, 0x02), tlv(2))),
    ("feature.singleBudAnc", packet(0x2B, 0xB4, tlv(1, 0x05), tlv(2))),
    ("feature.dropDetection", packet(0x2B, 0xB4, tlv(1, 0x07), tlv(2))),
    ("feature.earTip", packet(0x2B, 0xB4, tlv(1, 0x08), tlv(2))),
    ("feature.headControl", packet(0x2B, 0xB4, tlv(1, 0x0B))),
    ("feature.aiConversation", packet(0x2B, 0xB4, tlv(1, 0x1B), tlv(2))),
]


# The read requests the Windows handlers send, byte for byte (shape differs from the Android app).
HANDLER_READS = [
    ("win.anc", read(0x2B, 0x2A, 1, 2)),
    ("win.doubleTap", read(0x01, 0x20, 1, 2)),
    ("win.tripleTap", read(0x01, 0x26, 1, 2)),
    ("win.longPress", read(0x2B, 0x17, 1, 2)),
    ("win.noiseCycle", read(0x2B, 0x19, 1, 2)),
    ("win.swipe", read(0x2B, 0x1F, 1, 2)),
    ("win.language", read(0x0C, 0x02, 1, 2)),
    ("win.autoPause", read(0x2B, 0x11, 1)),
    ("win.soundQuality", read(0x2B, 0xA3, 1)),
    ("win.lowLatency", read(0x2B, 0x6C, 2)),
    ("win.equalizer", read(0x2B, 0x4A, 1, 2, 3, 4, 5, 6, 7, 8)),
    ("win.multipointHosts", read(0x2B, 0x31, 1)),
]


class Reader(threading.Thread):
    def __init__(self, sock):
        super().__init__(daemon=True)
        self.sock = sock
        self.buf = bytearray()
        self.frames = []  # (t, bytes)
        self.lock = threading.Lock()
        self.stop = False

    def run(self):
        while not self.stop:
            try:
                data = self.sock.recv(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            if not data:
                break
            self.buf += data
            while True:
                i = self.buf.find(0x5A)
                if i < 0:
                    self.buf.clear()
                    break
                if i:
                    del self.buf[:i]
                if len(self.buf) < 3:
                    break
                total = 3 + ((self.buf[1] << 8) | self.buf[2]) + 2
                if len(self.buf) < total:
                    break
                f = bytes(self.buf[:total])
                del self.buf[:total]
                with self.lock:
                    self.frames.append((time.time(), f))

    def take(self):
        with self.lock:
            out, self.frames = self.frames, []
        return out


def run(mac: str, port: int, requests=None):
    requests = requests or REQUESTS
    s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
    s.settimeout(8)
    t0 = time.time()
    try:
        s.connect((mac, port))
    except OSError as e:
        return {"port": port, "connected": False, "error": str(e), "secs": round(time.time() - t0, 2)}
    s.settimeout(0.5)
    r = Reader(s)
    r.start()
    time.sleep(1.0)
    result = {"port": port, "connected": True, "unsolicited": [hexs(f) for _, f in r.take()], "requests": []}
    for name, payload in requests:
        fr = frame(payload)
        try:
            s.sendall(fr)
        except OSError as e:
            result["requests"].append({"name": name, "sent": hexs(fr), "error": str(e)})
            break
        time.sleep(1.2)
        got = [hexs(f) for _, f in r.take()]
        result["requests"].append({"name": name, "sent": hexs(fr), "frames": got})
        if name == "deviceInfo" and not got:
            result["note"] = "no reply to device info: wrong channel?"
            break
    time.sleep(1.0)
    result["trailing"] = [hexs(f) for _, f in r.take()]
    r.stop = True
    s.close()
    return result


if __name__ == "__main__":
    args = sys.argv[1:]
    requests = REQUESTS
    if "--handler-reads" in args:
        args.remove("--handler-reads")
        requests = [REQUESTS[0]] + HANDLER_READS
    mac = args[0]
    out = []
    for p in args[1:]:
        res = run(mac, int(p), requests)
        out.append(res)
        if res.get("connected") and any(q.get("frames") for q in res.get("requests", [])):
            break
    print(json.dumps(out, indent=1))
