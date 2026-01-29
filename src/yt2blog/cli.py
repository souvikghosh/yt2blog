"""CLI interface for yt2blog using Typer."""

import sys
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from . import __version__
from .downloader import (
    VideoMetadata,
    get_playlist_videos,
    get_video_metadata,
    is_playlist_url,
)
from .exporter import Exporter, generate_filename
from .generator import ContentGenerator, OutputFormat
from .processor import TextProcessor
from .transcriber import get_transcript

app = typer.Typer(
    name="yt2blog",
    help="Convert YouTube videos to blog posts, Twitter threads, newsletters, and more.",
    add_completion=False,
)

console = Console()


def version_callback(value: bool):
    """Print version and exit."""
    if value:
        console.print(f"yt2blog version {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        Optional[bool],
        typer.Option(
            "--version",
            "-v",
            help="Show version and exit.",
            callback=version_callback,
            is_eager=True,
        ),
    ] = None,
):
    """YouTube to Blog Post Converter.

    Convert YouTube videos to polished blog posts, Twitter threads,
    newsletters, and more using rule-based content transformation.
    """
    pass


@app.command()
def convert(
    url: Annotated[str, typer.Argument(help="YouTube video URL")],
    format: Annotated[
        OutputFormat,
        typer.Option(
            "--format",
            "-f",
            help="Output format",
        ),
    ] = OutputFormat.BLOG,
    output: Annotated[
        Optional[Path],
        typer.Option(
            "--output",
            "-o",
            help="Output file path (default: auto-generated from title)",
        ),
    ] = None,
    output_dir: Annotated[
        Path,
        typer.Option(
            "--output-dir",
            "-d",
            help="Output directory",
        ),
    ] = Path.cwd(),
    html: Annotated[
        bool,
        typer.Option(
            "--html",
            help="Also generate HTML output",
        ),
    ] = False,
    pdf: Annotated[
        bool,
        typer.Option(
            "--pdf",
            help="Also generate PDF output (requires weasyprint)",
        ),
    ] = False,
    language: Annotated[
        str,
        typer.Option(
            "--language",
            "-l",
            help="Preferred transcript language code",
        ),
    ] = "en",
    whisper: Annotated[
        bool,
        typer.Option(
            "--whisper",
            help="Use Whisper for transcription if no captions available",
        ),
    ] = False,
    whisper_model: Annotated[
        str,
        typer.Option(
            "--whisper-model",
            help="Whisper model size (tiny, base, small, medium, large)",
        ),
    ] = "base",
):
    """Convert a YouTube video to the specified format.

    Examples:

        yt2blog https://youtube.com/watch?v=VIDEO_ID

        yt2blog URL --format thread -o my_thread.md

        yt2blog URL --format all --html --pdf
    """
    try:
        _process_video(
            url=url,
            format=format,
            output=output,
            output_dir=output_dir,
            html=html,
            pdf=pdf,
            language=language,
            whisper=whisper,
            whisper_model=whisper_model,
        )
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def playlist(
    url: Annotated[str, typer.Argument(help="YouTube playlist URL")],
    format: Annotated[
        OutputFormat,
        typer.Option(
            "--format",
            "-f",
            help="Output format",
        ),
    ] = OutputFormat.BLOG,
    output_dir: Annotated[
        Path,
        typer.Option(
            "--output-dir",
            "-d",
            help="Output directory for all files",
        ),
    ] = Path.cwd(),
    html: Annotated[
        bool,
        typer.Option(
            "--html",
            help="Also generate HTML output",
        ),
    ] = False,
    pdf: Annotated[
        bool,
        typer.Option(
            "--pdf",
            help="Also generate PDF output",
        ),
    ] = False,
    language: Annotated[
        str,
        typer.Option(
            "--language",
            "-l",
            help="Preferred transcript language code",
        ),
    ] = "en",
    limit: Annotated[
        Optional[int],
        typer.Option(
            "--limit",
            help="Maximum number of videos to process",
        ),
    ] = None,
):
    """Process all videos in a YouTube playlist.

    Examples:

        yt2blog playlist "https://youtube.com/playlist?list=PLAYLIST_ID"

        yt2blog playlist URL --format thread --limit 10
    """
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Fetching playlist...", total=None)

        try:
            video_urls = get_playlist_videos(url)
            if limit:
                video_urls = video_urls[:limit]

            progress.update(task, description=f"Found {len(video_urls)} videos")
        except Exception as e:
            console.print(f"[red]Error fetching playlist:[/red] {e}")
            raise typer.Exit(1)

    console.print(f"\nProcessing {len(video_urls)} videos...\n")

    success_count = 0
    error_count = 0

    for i, video_url in enumerate(video_urls, 1):
        console.print(f"[dim]({i}/{len(video_urls)})[/dim] Processing: {video_url}")

        try:
            _process_video(
                url=video_url,
                format=format,
                output=None,
                output_dir=output_dir,
                html=html,
                pdf=pdf,
                language=language,
                whisper=False,
                whisper_model="base",
                quiet=True,
            )
            success_count += 1
            console.print(f"  [green]✓[/green] Success")
        except Exception as e:
            error_count += 1
            console.print(f"  [red]✗[/red] Error: {e}")

    console.print(f"\n[bold]Complete:[/bold] {success_count} succeeded, {error_count} failed")


@app.command()
def batch(
    urls_file: Annotated[
        Path,
        typer.Argument(help="File containing YouTube URLs (one per line)"),
    ],
    format: Annotated[
        OutputFormat,
        typer.Option(
            "--format",
            "-f",
            help="Output format",
        ),
    ] = OutputFormat.BLOG,
    output_dir: Annotated[
        Path,
        typer.Option(
            "--output-dir",
            "-d",
            help="Output directory for all files",
        ),
    ] = Path.cwd(),
    html: Annotated[
        bool,
        typer.Option(
            "--html",
            help="Also generate HTML output",
        ),
    ] = False,
    pdf: Annotated[
        bool,
        typer.Option(
            "--pdf",
            help="Also generate PDF output",
        ),
    ] = False,
    language: Annotated[
        str,
        typer.Option(
            "--language",
            "-l",
            help="Preferred transcript language code",
        ),
    ] = "en",
):
    """Process multiple videos from a file containing URLs.

    The file should contain one YouTube URL per line.
    Empty lines and lines starting with # are ignored.

    Examples:

        yt2blog batch urls.txt

        yt2blog batch urls.txt --format newsletter -d output/
    """
    if not urls_file.exists():
        console.print(f"[red]Error:[/red] File not found: {urls_file}")
        raise typer.Exit(1)

    # Read URLs from file
    urls = []
    with open(urls_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                urls.append(line)

    if not urls:
        console.print("[yellow]No URLs found in file.[/yellow]")
        raise typer.Exit(0)

    console.print(f"Processing {len(urls)} URLs...\n")

    success_count = 0
    error_count = 0

    for i, url in enumerate(urls, 1):
        console.print(f"[dim]({i}/{len(urls)})[/dim] Processing: {url}")

        try:
            _process_video(
                url=url,
                format=format,
                output=None,
                output_dir=output_dir,
                html=html,
                pdf=pdf,
                language=language,
                whisper=False,
                whisper_model="base",
                quiet=True,
            )
            success_count += 1
            console.print(f"  [green]✓[/green] Success")
        except Exception as e:
            error_count += 1
            console.print(f"  [red]✗[/red] Error: {e}")

    console.print(f"\n[bold]Complete:[/bold] {success_count} succeeded, {error_count} failed")


def _process_video(
    url: str,
    format: OutputFormat,
    output: Optional[Path],
    output_dir: Path,
    html: bool,
    pdf: bool,
    language: str,
    whisper: bool,
    whisper_model: str,
    quiet: bool = False,
) -> Path:
    """Process a single video.

    Returns:
        Path to the main output file
    """
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        disable=quiet,
    ) as progress:
        # Step 1: Get video metadata
        task = progress.add_task("Fetching video metadata...", total=None)
        metadata = get_video_metadata(url)
        progress.update(task, description=f"Video: {metadata.title[:50]}...")

        # Step 2: Get transcript
        progress.update(task, description="Extracting transcript...")
        transcript = get_transcript(
            url,
            language=language,
            use_whisper_fallback=whisper,
            whisper_model=whisper_model,
        )
        progress.update(
            task,
            description=f"Transcript: {len(transcript.segments)} segments "
            f"({'auto' if transcript.is_auto_generated else 'manual'})",
        )

        # Step 3: Process transcript
        progress.update(task, description="Processing content...")
        processor = TextProcessor()
        processed = processor.process(
            transcript=transcript,
            video_title=metadata.title,
            video_url=metadata.url,
            channel=metadata.channel,
            duration=metadata.duration,
        )

        # Step 4: Generate content
        progress.update(task, description=f"Generating {format.value} format...")
        generator = ContentGenerator()
        content = generator.generate(processed, format)

        # Step 5: Export
        progress.update(task, description="Exporting...")
        exporter = Exporter()

        # Determine output path
        if output:
            output_path = output
        else:
            base_name = generate_filename(metadata.title, format.value)
            output_path = output_dir / f"{base_name}.md"

        # Export markdown
        md_path = exporter.export_markdown(content, output_path)

        # Export HTML if requested
        if html:
            html_path = output_path.with_suffix(".html")
            exporter.export_html(content, html_path, processed.title)

        # Export PDF if requested
        if pdf:
            try:
                pdf_path = output_path.with_suffix(".pdf")
                exporter.export_pdf(content, pdf_path, processed.title)
            except ImportError:
                if not quiet:
                    console.print(
                        "[yellow]Warning:[/yellow] PDF export requires weasyprint. "
                        "Install with: pip install weasyprint"
                    )

        progress.update(task, description="[green]Complete![/green]")

    if not quiet:
        console.print()
        console.print(
            Panel(
                f"[bold]{processed.title}[/bold]\n\n"
                f"Channel: {metadata.channel}\n"
                f"Duration: {processed.duration_formatted}\n"
                f"Transcript: {len(transcript.segments)} segments "
                f"({'auto-generated' if transcript.is_auto_generated else 'manual'})\n\n"
                f"[green]Output:[/green] {md_path}",
                title="✓ Conversion Complete",
                border_style="green",
            )
        )

    return md_path


# Allow running with just URL as first argument
@app.command(hidden=True, name="__default__")
def default_command(url: str):
    """Default command when only URL is provided."""
    convert(url)


if __name__ == "__main__":
    app()
