# yt2blog

Convert YouTube videos to blog posts, Twitter threads, newsletters, and more using rule-based content transformation. **Free to run, no API keys required.**

## Features

- **Multiple Output Formats**: Blog posts, Twitter threads, LinkedIn posts, newsletters, show notes
- **Smart Text Processing**: Removes filler words, fixes punctuation, structures content logically
- **Export Options**: Markdown, HTML, and PDF output
- **Batch Processing**: Process playlists or lists of URLs
- **No API Costs**: Uses YouTube's built-in captions and rule-based transformation

## Installation

```bash
# Clone the repository
cd ~/yt2blog

# Install in development mode
pip install -e .

# For PDF export support
pip install -e ".[pdf]"

# For Whisper transcription fallback
pip install -e ".[whisper]"

# Install everything
pip install -e ".[all]"
```

## Usage

### Basic Usage

```bash
# Convert a video to a blog post (default)
yt2blog https://youtube.com/watch?v=VIDEO_ID

# Specify output format
yt2blog URL --format blog          # Blog post (default)
yt2blog URL --format thread        # Twitter thread
yt2blog URL --format linkedin      # LinkedIn post
yt2blog URL --format newsletter    # Newsletter section
yt2blog URL --format show_notes    # Show notes
yt2blog URL --format all           # All formats

# Custom output file
yt2blog URL -o my_blog_post.md

# Generate HTML and PDF alongside Markdown
yt2blog URL --html --pdf

# Specify language for transcripts
yt2blog URL --language es
```

### Batch Processing

```bash
# Process an entire playlist
yt2blog playlist "https://youtube.com/playlist?list=PLAYLIST_ID"

# Limit number of videos
yt2blog playlist URL --limit 10

# Process a list of URLs from a file
yt2blog batch urls.txt

# urls.txt format:
# https://youtube.com/watch?v=VIDEO1
# https://youtube.com/watch?v=VIDEO2
# # This is a comment (ignored)
```

### Options

| Option | Short | Description |
|--------|-------|-------------|
| `--format` | `-f` | Output format (blog, thread, linkedin, newsletter, show_notes, all) |
| `--output` | `-o` | Custom output file path |
| `--output-dir` | `-d` | Output directory (default: current) |
| `--html` | | Also generate HTML output |
| `--pdf` | | Also generate PDF output |
| `--language` | `-l` | Transcript language code (default: en) |
| `--whisper` | | Use Whisper if no captions available |
| `--whisper-model` | | Whisper model size (tiny/base/small/medium/large) |
| `--version` | `-v` | Show version |
| `--help` | | Show help |

## How It Works

### 1. Transcript Extraction

Priority order:
1. Manual captions (highest quality)
2. Auto-generated captions (free, fast)
3. Whisper transcription (optional fallback)

### 2. Text Processing

- **Filler removal**: Removes "um", "uh", "you know", "like", etc.
- **Normalization**: Fixes punctuation, capitalization, stutters
- **Section detection**: Identifies topic shifts and list structures
- **Paragraph formation**: Groups content by pauses and topics

### 3. Content Generation

Uses Jinja2 templates to generate:
- Structured blog posts with headers and sections
- Twitter threads split into 280-character chunks
- Professional LinkedIn posts
- Newsletter-ready content
- Podcast-style show notes

## Output Structure

### Blog Post

```markdown
# Compelling Title

**TL;DR:** 2-3 sentence summary

## Introduction
Hook + context from video intro

## Key Points
### Point 1: Topic
Content transformed from transcript

## Key Takeaways
- Bullet point 1
- Bullet point 2

## Resources
- Video link
- Mentioned resources
```

### Twitter Thread

```
🧵 THREAD: Title

Summary

---
1/N

First point...

---
2/N

Second point...

...
```

## Dependencies

| Package | Purpose |
|---------|---------|
| yt-dlp | Video metadata extraction |
| youtube-transcript-api | Caption extraction |
| typer | CLI framework |
| rich | Terminal formatting |
| jinja2 | Template rendering |
| weasyprint | PDF export (optional) |
| openai-whisper | Fallback transcription (optional) |

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Format code
ruff format src/

# Lint
ruff check src/
```

## License

MIT
