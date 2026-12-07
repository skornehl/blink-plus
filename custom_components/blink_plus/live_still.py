"""A still from the open live view, for camera_image while a camera streams.

Blink's thumbnail only changes when the camera takes a snapshot or records a clip.
While a live view is open, a dashboard tile, a wall display or an automation that
asks for the camera image would otherwise get a picture from before the live view.
This reads one frame of the running live view instead. It never starts a live
view: it only joins one that is already open, as one more local client.
"""

import asyncio
import logging
import time
from fractions import Fraction

import av

_LOGGER = logging.getLogger(__name__)

# A frame is read at most this often per camera; callers in between get the last one.
MIN_INTERVAL_SECONDS = 1.0
# How long a read may take: a joining client waits for the next key frame.
READ_TIMEOUT_SECONDS = 8.0
JPEG_QUALITY = 5  # ffmpeg qscale for the JPEG (2 best, 31 worst)


def encode_jpeg(frame):
    """A JPEG of one decoded video frame, with PyAV's own encoder (no Pillow)."""
    frame = frame.reformat(format="yuvj420p")
    codec = av.CodecContext.create("mjpeg", "w")
    codec.width, codec.height = frame.width, frame.height
    codec.pix_fmt = "yuvj420p"
    codec.time_base = Fraction(1, 90000)
    codec.options = {"q:v": str(JPEG_QUALITY)}
    frame.pts = None
    packets = codec.encode(frame) + codec.encode(None)
    return b"".join(bytes(packet) for packet in packets) or None


def read_frame(url, timeout=READ_TIMEOUT_SECONDS):
    """Return one JPEG from the MPEG-TS stream at ``url``, or None.

    A client that joins a running stream gets the next key frame first; the
    decoder only returns pictures from there on.
    """
    deadline = time.monotonic() + timeout
    try:
        container = av.open(url, format="mpegts", timeout=timeout)
    except av.error.EOFError:
        return None  # the live view ended before any data
    try:
        stream = next((s for s in container.streams if s.type == "video"), None)
        if stream is None:
            return None
        for packet in container.demux(stream):
            if time.monotonic() > deadline:
                return None
            try:
                frames = packet.decode()
            except av.error.InvalidDataError:
                # A client that joins mid-stream starts inside a picture; the
                # decoder settles at the next key frame.
                continue
            for frame in frames:
                return encode_jpeg(frame)
        return None
    finally:
        container.close()


class LiveStill:
    """The last still read from one camera's open live view."""

    def __init__(self):
        self.image = None
        self.taken = 0.0
        self.lock = asyncio.Lock()

    async def get(self, hass, relay):
        """A JPEG of the running live view, or None when it is not streaming."""
        if relay is None or not relay.live:
            return None
        async with self.lock:
            if self.image is not None and time.monotonic() - self.taken < MIN_INTERVAL_SECONDS:
                return self.image
            try:
                url = await relay.source()
                image = await asyncio.wait_for(
                    hass.async_add_executor_job(read_frame, url),
                    READ_TIMEOUT_SECONDS + 2,
                )
            except Exception as err:  # noqa: BLE001 - PyAV and sockets raise many kinds
                _LOGGER.debug("No live still (%s)", type(err).__name__)
                return None
            if image:
                self.image, self.taken = image, time.monotonic()
            return image
