"""Reading one JPEG from an MPEG-TS stream, joined mid-stream like a late client."""

import importlib.util
import io
from pathlib import Path
import socket
import threading
import time
import unittest

import av

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "blink_plus"
spec = importlib.util.spec_from_file_location("live_still", ROOT / "live_still.py")
live_still = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live_still)


def mpegts(frames=60):
    buffer = io.BytesIO()
    out = av.open(buffer, "w", format="mpegts")
    stream = out.add_stream("mpeg2video", rate=15)
    stream.width, stream.height, stream.pix_fmt = 160, 120, "yuv420p"
    stream.gop_size = 15
    for index in range(frames):
        frame = av.VideoFrame(width=160, height=120, format="yuv420p")
        frame.pts = index
        for packet in stream.encode(frame):
            out.mux(packet)
    for packet in stream.encode(None):
        out.mux(packet)
    out.close()
    return buffer.getvalue()


def serve(data):
    """A loopback source like the relay's, sending ``data`` to one client."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def run():
        connection, _ = server.accept()
        connection.sendall(data)
        time.sleep(1)
        connection.close()
        server.close()

    threading.Thread(target=run, daemon=True).start()
    return f"tcp://127.0.0.1:{server.getsockname()[1]}"


class LiveStillTests(unittest.TestCase):
    def test_read_frame_from_a_running_stream(self):
        data = mpegts()
        # From the start, inside the first packets, and well into the stream.
        for offset in (0, 1000, int(len(data) * 0.4)):
            with self.subTest(offset=offset):
                image = live_still.read_frame(serve(data[offset:]), timeout=5)
                self.assertTrue(image and image.startswith(b"\xff\xd8"))

    def test_read_frame_without_video_gives_none(self):
        self.assertIsNone(live_still.read_frame(serve(b""), timeout=2))

    def test_encode_jpeg(self):
        frame = av.VideoFrame(width=64, height=48, format="yuv420p")
        self.assertTrue(live_still.encode_jpeg(frame).startswith(b"\xff\xd8"))


if __name__ == "__main__":
    unittest.main()
