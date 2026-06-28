"""HTTP range streaming over televault's chunked-on-Telegram files.

Ported in spirit from StreamVault's range streamer, adapted to televault's
encrypt(compress(chunk)) layout so video can be played with seeking and
decrypted on the fly, without ever downloading the whole file.
"""

from .range import RangeRequest, parse_range, stream_file

__all__ = ["RangeRequest", "parse_range", "stream_file"]
