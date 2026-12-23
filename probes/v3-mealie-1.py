# dir: tests/unit_tests
from pathlib import Path
from unittest.mock import patch
import yt_dlp
from mealie.services.openai import transcription
from probe_kit import call

F = lambda i, v, a, **k: {"format_id": i, "url": "http://x/" + i, "ext": "mp4" if v != "none" else "m4a", "vcodec": v, "acodec": a, "protocol": "http", **k}


def _choose(opts, formats):
    with yt_dlp.YoutubeDL({"quiet": True, "format": opts["format"]}) as y:
        sel = y.build_format_selector(opts["format"])
        return [f["format_id"] for f in sel({"formats": formats, "has_merged_format": True, "incomplete_formats": False})]


def test_options():
    seen = []

    class Fake:
        def __init__(self, o):
            seen.append(o)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download):
            return {"title": "t", "description": "d"}

    with patch.object(yt_dlp, "YoutubeDL", Fake):
        call("download", transcription.download_video, "https://www.tiktok.com/@a/video/1", Path("/tmp/probe-video"))
    call("options", lambda: seen[0])
    audio, small, big = F("audio", "none", "aac", abr=128), F("small", "h264", "aac", height=360, tbr=300), F("big", "h265", "aac", height=1080, tbr=3000)
    silent = F("silent", "h264", "none", height=720, tbr=900)
    for name, fs in (("sound track beside the videos", [audio, small, big]), ("only audio", [audio]), ("video without sound, and audio", [audio, silent]), ("one video", [big])):
        call(name, _choose, seen[0], fs)
