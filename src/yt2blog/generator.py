"""Content generator using Jinja2 templates.

Generates blog posts, Twitter threads, LinkedIn posts, newsletters,
and show notes from processed transcripts.
"""

import re
import textwrap
from enum import Enum
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .processor import ProcessedContent


class OutputFormat(str, Enum):
    """Available output formats."""

    BLOG = "blog"
    THREAD = "thread"
    LINKEDIN = "linkedin"
    NEWSLETTER = "newsletter"
    SHOW_NOTES = "show_notes"
    ALL = "all"


# Template file mapping
TEMPLATE_MAP = {
    OutputFormat.BLOG: "blog_post.jinja2",
    OutputFormat.THREAD: "twitter_thread.jinja2",
    OutputFormat.LINKEDIN: "linkedin_post.jinja2",
    OutputFormat.NEWSLETTER: "newsletter.jinja2",
    OutputFormat.SHOW_NOTES: "show_notes.jinja2",
}


class ContentGenerator:
    """Generate content from processed transcripts using templates."""

    def __init__(self, templates_dir: Optional[Path] = None):
        """Initialize the generator.

        Args:
            templates_dir: Path to templates directory. If None, uses
                          the default templates bundled with the package.
        """
        if templates_dir is None:
            # Use bundled templates
            templates_dir = Path(__file__).parent.parent.parent / "templates"

        self.templates_dir = templates_dir
        self.env = Environment(
            loader=FileSystemLoader(str(templates_dir)),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

        # Add custom filters
        self.env.filters["truncate"] = self._truncate_filter
        self.env.filters["tweet_split"] = self._tweet_split_filter

    def generate(
        self,
        content: ProcessedContent,
        output_format: OutputFormat = OutputFormat.BLOG,
    ) -> str:
        """Generate content in the specified format.

        Args:
            content: Processed content from TextProcessor
            output_format: Desired output format

        Returns:
            Generated content as a string
        """
        if output_format == OutputFormat.ALL:
            return self._generate_all(content)

        template_name = TEMPLATE_MAP.get(output_format)
        if not template_name:
            raise ValueError(f"Unknown output format: {output_format}")

        template = self.env.get_template(template_name)

        # Prepare context based on format
        context = self._prepare_context(content, output_format)

        return template.render(**context)

    def generate_all(self, content: ProcessedContent) -> dict[OutputFormat, str]:
        """Generate content in all formats.

        Args:
            content: Processed content from TextProcessor

        Returns:
            Dictionary mapping format to generated content
        """
        results = {}
        for fmt in OutputFormat:
            if fmt != OutputFormat.ALL:
                results[fmt] = self.generate(content, fmt)
        return results

    def _generate_all(self, content: ProcessedContent) -> str:
        """Generate all formats combined into one document."""
        all_content = self.generate_all(content)

        parts = [
            "# All Formats\n",
            "## Blog Post\n\n",
            all_content[OutputFormat.BLOG],
            "\n\n---\n\n## Twitter Thread\n\n",
            all_content[OutputFormat.THREAD],
            "\n\n---\n\n## LinkedIn Post\n\n",
            all_content[OutputFormat.LINKEDIN],
            "\n\n---\n\n## Newsletter\n\n",
            all_content[OutputFormat.NEWSLETTER],
            "\n\n---\n\n## Show Notes\n\n",
            all_content[OutputFormat.SHOW_NOTES],
        ]

        return "".join(parts)

    def _prepare_context(
        self, content: ProcessedContent, output_format: OutputFormat
    ) -> dict:
        """Prepare template context based on output format."""
        context = {
            "title": content.title,
            "summary": content.summary,
            "introduction": content.introduction,
            "sections": content.sections,
            "takeaways": content.takeaways,
            "quotes": content.quotes,
            "video_url": content.video_url,
            "video_title": content.video_title,
            "channel": content.channel,
            "duration_formatted": content.duration_formatted,
        }

        # Format-specific additions
        if output_format == OutputFormat.THREAD:
            context["tweets"] = self._create_tweets(content)
            context["total_tweets"] = len(context["tweets"]) + 2  # +2 for intro and outro

        return context

    def _create_tweets(self, content: ProcessedContent, max_length: int = 280) -> list[str]:
        """Convert content into tweet-sized chunks.

        Args:
            content: Processed content
            max_length: Maximum tweet length (default 280)

        Returns:
            List of tweet strings
        """
        tweets = []

        # Add key points from each section
        for section in content.sections:
            # Get first paragraph or list items
            if section.is_list and section.list_items:
                for item in section.list_items[:2]:
                    tweet = self._fit_to_tweet(item, max_length)
                    if tweet:
                        tweets.append(tweet)
            else:
                # Take first sentence or two from content
                sentences = re.split(r"(?<=[.!?])\s+", section.content)
                tweet_content = ""
                for sent in sentences[:2]:
                    if len(tweet_content) + len(sent) + 1 <= max_length - 10:
                        tweet_content += sent + " "
                    else:
                        break
                if tweet_content.strip():
                    tweets.append(tweet_content.strip())

        # Add takeaways as tweets
        for takeaway in content.takeaways[:3]:
            tweet = self._fit_to_tweet(f"💡 {takeaway}", max_length)
            if tweet:
                tweets.append(tweet)

        # Add quotes
        for quote in content.quotes[:2]:
            tweet = self._fit_to_tweet(f'"{quote}"', max_length)
            if tweet:
                tweets.append(tweet)

        return tweets[:10]  # Limit thread length

    def _fit_to_tweet(self, text: str, max_length: int = 280) -> str:
        """Fit text to tweet length, truncating if necessary."""
        text = text.strip()
        if len(text) <= max_length:
            return text

        # Truncate at word boundary
        truncated = textwrap.shorten(text, width=max_length - 3, placeholder="...")
        return truncated

    def _truncate_filter(self, text: str, length: int = 300) -> str:
        """Jinja2 filter to truncate text."""
        if len(text) <= length:
            return text
        return textwrap.shorten(text, width=length, placeholder="...")

    def _tweet_split_filter(self, text: str, max_length: int = 280) -> list[str]:
        """Jinja2 filter to split text into tweet-sized chunks."""
        if len(text) <= max_length:
            return [text]

        chunks = []
        words = text.split()
        current_chunk = ""

        for word in words:
            if len(current_chunk) + len(word) + 1 <= max_length - 5:
                current_chunk += word + " "
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip() + "...")
                current_chunk = "..." + word + " "

        if current_chunk:
            chunks.append(current_chunk.strip())

        return chunks
