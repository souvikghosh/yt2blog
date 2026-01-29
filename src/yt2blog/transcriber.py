"""Transcript extraction from YouTube videos.

Priority order:
1. YouTube's manual captions (highest quality)
2. YouTube's auto-generated captions (free, fast)
3. Whisper transcription fallback (requires audio download)
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

from .downloader import download_audio, extract_video_id


@dataclass
class TranscriptSegment:
    """A segment of transcript with timing information."""

    text: str
    start: float  # Start time in seconds
    duration: float  # Duration in seconds

    @property
    def end(self) -> float:
        """End time in seconds."""
        return self.start + self.duration


@dataclass
class Transcript:
    """Complete transcript with metadata."""

    segments: list[TranscriptSegment]
    language: str
    is_auto_generated: bool
    source: str  # 'youtube', 'whisper'

    @property
    def full_text(self) -> str:
        """Get the complete transcript as a single string."""
        return " ".join(seg.text for seg in self.segments)

    @property
    def duration(self) -> float:
        """Total duration of the transcript in seconds."""
        if not self.segments:
            return 0
        return self.segments[-1].end


def get_youtube_transcript(
    url: str, language: str = "en", include_auto_generated: bool = True
) -> Transcript:
    """Get transcript from YouTube's caption system.

    Args:
        url: YouTube video URL or video ID
        language: Preferred language code (default: 'en')
        include_auto_generated: Whether to use auto-generated captions
                               if manual ones aren't available

    Returns:
        Transcript object

    Raises:
        NoTranscriptFound: If no transcript is available
        TranscriptsDisabled: If transcripts are disabled for the video
        VideoUnavailable: If the video cannot be accessed
    """
    video_id = extract_video_id(url)

    # Create API instance (new API since youtube-transcript-api 1.0)
    ytt_api = YouTubeTranscriptApi()

    try:
        transcript_list = ytt_api.list(video_id)
    except Exception as e:
        raise NoTranscriptFound(video_id, [], str(e))

    transcript_data = None
    is_auto_generated = False

    # Try to find manual transcript first
    try:
        transcript = transcript_list.find_manually_created_transcript([language])
        transcript_data = transcript.fetch()
        is_auto_generated = False
    except NoTranscriptFound:
        pass

    # Fall back to auto-generated if allowed
    if transcript_data is None and include_auto_generated:
        try:
            transcript = transcript_list.find_generated_transcript([language])
            transcript_data = transcript.fetch()
            is_auto_generated = True
        except NoTranscriptFound:
            pass

    # Try any available transcript if preferred language not found
    if transcript_data is None:
        try:
            # Get first available transcript
            for transcript in transcript_list:
                if not transcript.is_generated or include_auto_generated:
                    transcript_data = transcript.fetch()
                    is_auto_generated = transcript.is_generated
                    break
        except Exception:
            pass

    if transcript_data is None:
        raise NoTranscriptFound(video_id, [language], "No suitable transcript found")

    segments = [
        TranscriptSegment(
            text=_clean_transcript_text(entry.text),
            start=entry.start,
            duration=entry.duration,
        )
        for entry in transcript_data
    ]

    return Transcript(
        segments=segments,
        language=language,
        is_auto_generated=is_auto_generated,
        source="youtube",
    )


def get_whisper_transcript(
    url: str, output_dir: Optional[Path] = None, model_size: str = "base"
) -> Transcript:
    """Transcribe video using OpenAI's Whisper model.

    This is a fallback for videos without captions. Requires the
    openai-whisper package to be installed.

    Args:
        url: YouTube video URL
        output_dir: Directory for temporary audio file
        model_size: Whisper model size ('tiny', 'base', 'small', 'medium', 'large')

    Returns:
        Transcript object

    Raises:
        ImportError: If whisper is not installed
    """
    try:
        import whisper
    except ImportError:
        raise ImportError(
            "Whisper is not installed. Install with: pip install openai-whisper"
        )

    # Download audio
    if output_dir is None:
        output_dir = Path.cwd() / ".yt2blog_cache"
    output_dir.mkdir(parents=True, exist_ok=True)

    audio_path = download_audio(url, output_dir)

    try:
        # Load model and transcribe
        model = whisper.load_model(model_size)
        result = model.transcribe(str(audio_path))

        segments = []
        for seg in result["segments"]:
            segments.append(
                TranscriptSegment(
                    text=_clean_transcript_text(seg["text"]),
                    start=seg["start"],
                    duration=seg["end"] - seg["start"],
                )
            )

        return Transcript(
            segments=segments,
            language=result.get("language", "en"),
            is_auto_generated=True,
            source="whisper",
        )
    finally:
        # Clean up audio file
        if audio_path.exists():
            audio_path.unlink()


def get_transcript(
    url: str,
    language: str = "en",
    use_whisper_fallback: bool = False,
    whisper_model: str = "base",
    cache_dir: Optional[Path] = None,
) -> Transcript:
    """Get transcript from YouTube, with optional Whisper fallback.

    This is the main entry point for getting transcripts. It tries
    YouTube captions first, then falls back to Whisper if enabled.

    Args:
        url: YouTube video URL
        language: Preferred language code
        use_whisper_fallback: Whether to use Whisper if no captions available
        whisper_model: Whisper model size for fallback
        cache_dir: Directory for caching audio files

    Returns:
        Transcript object

    Raises:
        NoTranscriptFound: If no transcript available and Whisper not enabled
    """
    try:
        return get_youtube_transcript(url, language=language)
    except (NoTranscriptFound, TranscriptsDisabled, VideoUnavailable) as e:
        if use_whisper_fallback:
            return get_whisper_transcript(
                url, output_dir=cache_dir, model_size=whisper_model
            )
        raise e


def _clean_transcript_text(text: str) -> str:
    """Clean transcript text of common artifacts.

    Args:
        text: Raw transcript text

    Returns:
        Cleaned text
    """
    # Remove music/sound effect markers
    text = re.sub(r"\[.*?\]", "", text)
    text = re.sub(r"\(.*?\)", "", text)

    # Normalize whitespace
    text = " ".join(text.split())

    return text.strip()
