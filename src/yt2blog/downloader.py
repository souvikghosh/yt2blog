"""YouTube video metadata and audio downloader using yt-dlp."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yt_dlp


@dataclass
class VideoMetadata:
    """Metadata extracted from a YouTube video."""

    video_id: str
    title: str
    description: str
    channel: str
    channel_url: str
    duration: int  # seconds
    upload_date: str
    view_count: int
    like_count: Optional[int]
    url: str
    thumbnail_url: str
    tags: list[str]


def extract_video_id(url: str) -> str:
    """Extract video ID from various YouTube URL formats.

    Supports:
    - https://www.youtube.com/watch?v=VIDEO_ID
    - https://youtu.be/VIDEO_ID
    - https://www.youtube.com/embed/VIDEO_ID
    - https://www.youtube.com/v/VIDEO_ID
    """
    patterns = [
        r"(?:v=|/)([0-9A-Za-z_-]{11})(?:[&?/]|$)",
        r"(?:embed/|v/)([0-9A-Za-z_-]{11})",
        r"^([0-9A-Za-z_-]{11})$",
    ]

    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)

    raise ValueError(f"Could not extract video ID from URL: {url}")


def get_video_metadata(url: str) -> VideoMetadata:
    """Extract metadata from a YouTube video without downloading.

    Args:
        url: YouTube video URL

    Returns:
        VideoMetadata object with video information

    Raises:
        yt_dlp.DownloadError: If video cannot be accessed
    """
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    return VideoMetadata(
        video_id=info.get("id", ""),
        title=info.get("title", ""),
        description=info.get("description", ""),
        channel=info.get("channel", info.get("uploader", "")),
        channel_url=info.get("channel_url", info.get("uploader_url", "")),
        duration=info.get("duration", 0),
        upload_date=info.get("upload_date", ""),
        view_count=info.get("view_count", 0),
        like_count=info.get("like_count"),
        url=info.get("webpage_url", url),
        thumbnail_url=info.get("thumbnail", ""),
        tags=info.get("tags", []) or [],
    )


def download_audio(url: str, output_dir: Path, filename: Optional[str] = None) -> Path:
    """Download audio from a YouTube video for transcription.

    Args:
        url: YouTube video URL
        output_dir: Directory to save the audio file
        filename: Optional filename (without extension). If not provided,
                  uses the video ID.

    Returns:
        Path to the downloaded audio file

    Raises:
        yt_dlp.DownloadError: If download fails
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    video_id = extract_video_id(url)
    output_name = filename or video_id
    output_path = output_dir / f"{output_name}.%(ext)s"

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(output_path),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
        "quiet": True,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    # Return the actual output path with mp3 extension
    return output_dir / f"{output_name}.mp3"


def get_playlist_videos(playlist_url: str) -> list[str]:
    """Extract all video URLs from a YouTube playlist.

    Args:
        playlist_url: YouTube playlist URL

    Returns:
        List of video URLs in the playlist
    """
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(playlist_url, download=False)

    if "entries" not in info:
        raise ValueError("URL does not appear to be a playlist")

    video_urls = []
    for entry in info["entries"]:
        if entry and entry.get("url"):
            # Construct full URL from video ID
            video_id = entry.get("id") or entry.get("url")
            video_urls.append(f"https://www.youtube.com/watch?v={video_id}")

    return video_urls


def is_playlist_url(url: str) -> bool:
    """Check if a URL is a YouTube playlist.

    Args:
        url: YouTube URL to check

    Returns:
        True if URL is a playlist
    """
    return "playlist" in url.lower() or "list=" in url
