"""Text processing engine for transforming transcripts into structured content.

Features:
- Filler word removal
- Text normalization
- Section detection (topic shifts, lists, quotes)
- Paragraph formation based on pauses and topic similarity
"""

import re
from dataclasses import dataclass, field
from typing import Optional

from .transcriber import Transcript, TranscriptSegment


# Common filler words and phrases to remove
FILLER_WORDS = {
    "um",
    "uh",
    "uhm",
    "umm",
    "er",
    "ah",
    "like",
    "you know",
    "i mean",
    "basically",
    "actually",
    "literally",
    "honestly",
    "right",
    "okay so",
    "so basically",
    "kind of",
    "sort of",
    "sort of like",
    "pretty much",
    "more or less",
}

# Patterns that indicate list items
LIST_PATTERNS = [
    r"\b(first|firstly|first of all)\b",
    r"\b(second|secondly)\b",
    r"\b(third|thirdly)\b",
    r"\b(fourth|fourthly)\b",
    r"\b(fifth|fifthly)\b",
    r"\b(number one|number two|number three|number four|number five)\b",
    r"\b(one,|two,|three,|four,|five,)\b",
    r"\b(next|finally|lastly|last but not least)\b",
    r"\b(another thing|another point|also|additionally)\b",
]

# Transition phrases that indicate topic shifts
TRANSITION_PHRASES = [
    "now let's talk about",
    "moving on to",
    "let's move on",
    "the next thing",
    "another important",
    "speaking of",
    "on that note",
    "that brings us to",
    "so now",
    "but here's the thing",
    "here's what's interesting",
    "what's really important",
    "the key takeaway",
    "to summarize",
    "in conclusion",
    "to wrap up",
    "before we finish",
]


@dataclass
class Section:
    """A section of processed content."""

    title: str
    content: str
    subsections: list["Section"] = field(default_factory=list)
    is_list: bool = False
    list_items: list[str] = field(default_factory=list)


@dataclass
class ProcessedContent:
    """Fully processed content ready for template rendering."""

    title: str
    summary: str
    introduction: str
    sections: list[Section]
    takeaways: list[str]
    quotes: list[str]
    video_url: str
    video_title: str
    channel: str
    duration_formatted: str


class TextProcessor:
    """Process transcript text into structured content."""

    def __init__(
        self,
        min_pause_for_break: float = 2.0,
        min_section_sentences: int = 3,
        max_paragraph_sentences: int = 5,
    ):
        """Initialize the processor.

        Args:
            min_pause_for_break: Minimum pause duration (seconds) to indicate paragraph break
            min_section_sentences: Minimum sentences to form a section
            max_paragraph_sentences: Maximum sentences per paragraph
        """
        self.min_pause_for_break = min_pause_for_break
        self.min_section_sentences = min_section_sentences
        self.max_paragraph_sentences = max_paragraph_sentences

    def process(
        self,
        transcript: Transcript,
        video_title: str,
        video_url: str,
        channel: str,
        duration: int,
    ) -> ProcessedContent:
        """Process a transcript into structured content.

        Args:
            transcript: The transcript to process
            video_title: Original video title
            video_url: URL of the video
            channel: Channel name
            duration: Video duration in seconds

        Returns:
            ProcessedContent ready for template rendering
        """
        # Clean the transcript
        cleaned_segments = self._clean_segments(transcript.segments)

        # Detect paragraph breaks based on pauses
        paragraphs = self._form_paragraphs(cleaned_segments)

        # Detect sections based on topic shifts
        sections = self._detect_sections(paragraphs)

        # Extract key information
        summary = self._generate_summary(paragraphs)
        introduction = self._extract_introduction(paragraphs)
        takeaways = self._extract_takeaways(paragraphs)
        quotes = self._extract_quotes(paragraphs)

        # Generate a compelling title
        title = self._generate_title(video_title, paragraphs)

        return ProcessedContent(
            title=title,
            summary=summary,
            introduction=introduction,
            sections=sections,
            takeaways=takeaways,
            quotes=quotes,
            video_url=video_url,
            video_title=video_title,
            channel=channel,
            duration_formatted=self._format_duration(duration),
        )

    def _clean_segments(
        self, segments: list[TranscriptSegment]
    ) -> list[TranscriptSegment]:
        """Clean transcript segments of filler words and artifacts."""
        cleaned = []
        for seg in segments:
            text = self._clean_text(seg.text)
            if text:  # Only keep non-empty segments
                cleaned.append(
                    TranscriptSegment(text=text, start=seg.start, duration=seg.duration)
                )
        return cleaned

    def _clean_text(self, text: str) -> str:
        """Clean a text string of filler words and normalize it."""
        # Convert to lowercase for filler matching
        lower_text = text.lower()

        # Remove filler words (case insensitive)
        for filler in FILLER_WORDS:
            # Match filler at word boundaries
            pattern = r"\b" + re.escape(filler) + r"\b"
            lower_text = re.sub(pattern, "", lower_text, flags=re.IGNORECASE)

        # Remove repeated words (stutters)
        lower_text = re.sub(r"\b(\w+)(\s+\1)+\b", r"\1", lower_text, flags=re.IGNORECASE)

        # Normalize whitespace
        text = " ".join(lower_text.split())

        # Fix basic punctuation
        text = self._fix_punctuation(text)

        # Capitalize first letter of sentences
        text = self._capitalize_sentences(text)

        return text.strip()

    def _fix_punctuation(self, text: str) -> str:
        """Fix common punctuation issues."""
        # Remove spaces before punctuation
        text = re.sub(r"\s+([.,!?;:])", r"\1", text)

        # Add space after punctuation if missing
        text = re.sub(r"([.,!?;:])([A-Za-z])", r"\1 \2", text)

        # Fix multiple punctuation
        text = re.sub(r"[.]+", ".", text)
        text = re.sub(r"[,]+", ",", text)

        # Ensure sentences end with punctuation
        if text and text[-1] not in ".!?":
            text += "."

        return text

    def _capitalize_sentences(self, text: str) -> str:
        """Capitalize the first letter of each sentence."""
        # Split on sentence-ending punctuation
        sentences = re.split(r"([.!?]+\s*)", text)
        result = []

        for i, part in enumerate(sentences):
            if i == 0 or (i > 0 and re.match(r"[.!?]+\s*", sentences[i - 1])):
                # This is a sentence start
                part = part.capitalize() if part else part
            result.append(part)

        return "".join(result)

    def _form_paragraphs(self, segments: list[TranscriptSegment]) -> list[str]:
        """Form paragraphs based on pause patterns and sentence grouping."""
        if not segments:
            return []

        paragraphs = []
        current_paragraph = []
        current_sentences = 0

        for i, seg in enumerate(segments):
            current_paragraph.append(seg.text)

            # Count sentences in this segment
            sentences_in_seg = len(re.findall(r"[.!?]+", seg.text))
            current_sentences += max(1, sentences_in_seg)

            # Check for paragraph break conditions
            should_break = False

            # Check for pause between segments
            if i < len(segments) - 1:
                next_seg = segments[i + 1]
                pause = next_seg.start - seg.end
                if pause >= self.min_pause_for_break:
                    should_break = True

            # Check for topic transition
            if any(
                phrase in seg.text.lower() for phrase in TRANSITION_PHRASES
            ):
                should_break = True

            # Check for max paragraph length
            if current_sentences >= self.max_paragraph_sentences:
                should_break = True

            if should_break and current_paragraph:
                paragraphs.append(" ".join(current_paragraph))
                current_paragraph = []
                current_sentences = 0

        # Add remaining content
        if current_paragraph:
            paragraphs.append(" ".join(current_paragraph))

        return paragraphs

    def _detect_sections(self, paragraphs: list[str]) -> list[Section]:
        """Detect sections based on topic shifts and transitions."""
        if not paragraphs:
            return []

        sections = []
        current_section_paragraphs = []
        current_title = "Introduction"

        for para in paragraphs:
            # Check for section transition
            transition_found = False
            for phrase in TRANSITION_PHRASES:
                if phrase in para.lower():
                    # Save current section
                    if current_section_paragraphs:
                        sections.append(
                            Section(
                                title=current_title,
                                content="\n\n".join(current_section_paragraphs),
                                is_list=self._is_list_section(current_section_paragraphs),
                                list_items=self._extract_list_items(
                                    current_section_paragraphs
                                ),
                            )
                        )

                    # Start new section
                    current_title = self._generate_section_title(para)
                    current_section_paragraphs = [para]
                    transition_found = True
                    break

            if not transition_found:
                current_section_paragraphs.append(para)

        # Add final section
        if current_section_paragraphs:
            sections.append(
                Section(
                    title=current_title,
                    content="\n\n".join(current_section_paragraphs),
                    is_list=self._is_list_section(current_section_paragraphs),
                    list_items=self._extract_list_items(current_section_paragraphs),
                )
            )

        # If only one section, split it into logical parts
        if len(sections) == 1 and len(paragraphs) > 3:
            sections = self._split_into_sections(paragraphs)

        return sections

    def _split_into_sections(self, paragraphs: list[str]) -> list[Section]:
        """Split content into roughly equal sections with generated titles."""
        if len(paragraphs) < 3:
            return [
                Section(
                    title="Main Content",
                    content="\n\n".join(paragraphs),
                )
            ]

        # Split into 3-5 sections
        num_sections = min(5, max(3, len(paragraphs) // 3))
        section_size = len(paragraphs) // num_sections

        sections = []
        for i in range(num_sections):
            start = i * section_size
            end = start + section_size if i < num_sections - 1 else len(paragraphs)
            section_paragraphs = paragraphs[start:end]

            if section_paragraphs:
                title = self._generate_section_title(section_paragraphs[0])
                sections.append(
                    Section(
                        title=title,
                        content="\n\n".join(section_paragraphs),
                        is_list=self._is_list_section(section_paragraphs),
                        list_items=self._extract_list_items(section_paragraphs),
                    )
                )

        return sections

    def _generate_section_title(self, paragraph: str) -> str:
        """Generate a section title from a paragraph."""
        # Take first sentence
        sentences = re.split(r"[.!?]+", paragraph)
        if not sentences:
            return "Section"

        first_sentence = sentences[0].strip()

        # Remove common starting phrases
        for phrase in TRANSITION_PHRASES:
            if first_sentence.lower().startswith(phrase):
                first_sentence = first_sentence[len(phrase) :].strip()

        # Truncate to reasonable length
        words = first_sentence.split()
        if len(words) > 7:
            first_sentence = " ".join(words[:7]) + "..."

        # Title case
        return first_sentence.title() if first_sentence else "Section"

    def _is_list_section(self, paragraphs: list[str]) -> bool:
        """Check if paragraphs form a list structure."""
        text = " ".join(paragraphs)
        matches = sum(1 for pattern in LIST_PATTERNS if re.search(pattern, text, re.I))
        return matches >= 2

    def _extract_list_items(self, paragraphs: list[str]) -> list[str]:
        """Extract list items from paragraphs."""
        items = []
        text = " ".join(paragraphs)

        # Split by list indicators
        for pattern in LIST_PATTERNS:
            matches = re.split(pattern, text, flags=re.IGNORECASE)
            if len(matches) > 1:
                for match in matches[1:]:  # Skip first part before any marker
                    # Clean up and add
                    item = match.strip()
                    if item and len(item) > 10:
                        # Take first sentence
                        sentences = re.split(r"[.!?]+", item)
                        if sentences:
                            items.append(sentences[0].strip())

        return items[:5]  # Limit to 5 items

    def _generate_summary(self, paragraphs: list[str]) -> str:
        """Generate a 2-3 sentence summary from the content."""
        if not paragraphs:
            return ""

        # Take key sentences from beginning and end
        all_text = " ".join(paragraphs)
        sentences = re.split(r"(?<=[.!?])\s+", all_text)

        if len(sentences) <= 3:
            return all_text

        # Get first sentence and a key sentence from middle/end
        summary_parts = [sentences[0]]

        # Look for conclusion sentences
        for sent in reversed(sentences[-5:]):
            if any(
                phrase in sent.lower()
                for phrase in ["important", "key", "remember", "takeaway", "summary"]
            ):
                summary_parts.append(sent)
                break
        else:
            # Just use a middle sentence
            mid_idx = len(sentences) // 2
            summary_parts.append(sentences[mid_idx])

        return " ".join(summary_parts)

    def _extract_introduction(self, paragraphs: list[str]) -> str:
        """Extract or generate an introduction."""
        if not paragraphs:
            return ""

        # Use first 1-2 paragraphs
        intro_paragraphs = paragraphs[:2]
        return "\n\n".join(intro_paragraphs)

    def _extract_takeaways(self, paragraphs: list[str]) -> list[str]:
        """Extract key takeaways from the content."""
        takeaways = []
        all_text = " ".join(paragraphs)
        sentences = re.split(r"(?<=[.!?])\s+", all_text)

        # Look for sentences with takeaway indicators
        indicators = [
            "important",
            "key",
            "remember",
            "takeaway",
            "crucial",
            "essential",
            "must",
            "should",
            "need to",
            "don't forget",
        ]

        for sent in sentences:
            if any(ind in sent.lower() for ind in indicators):
                clean_sent = sent.strip()
                if clean_sent and len(clean_sent) > 20:
                    takeaways.append(clean_sent)

        # If not enough takeaways found, generate from sections
        if len(takeaways) < 3:
            # Take first sentence from different parts
            chunk_size = max(1, len(sentences) // 5)
            for i in range(0, len(sentences), chunk_size):
                if len(takeaways) >= 5:
                    break
                sent = sentences[i].strip()
                if sent and len(sent) > 20 and sent not in takeaways:
                    takeaways.append(sent)

        return takeaways[:5]

    def _extract_quotes(self, paragraphs: list[str]) -> list[str]:
        """Extract quotable moments (short, impactful sentences)."""
        quotes = []
        all_text = " ".join(paragraphs)
        sentences = re.split(r"(?<=[.!?])\s+", all_text)

        for sent in sentences:
            sent = sent.strip()
            # Look for short, impactful sentences
            word_count = len(sent.split())
            if 5 <= word_count <= 15:
                # Check for impact indicators
                if any(
                    char in sent for char in ["!", "?"]
                ) or sent[0].isupper():
                    quotes.append(sent)

        return quotes[:3]

    def _generate_title(self, video_title: str, paragraphs: list[str]) -> str:
        """Generate a compelling blog title."""
        # Clean up video title
        title = video_title

        # Remove common YouTube title patterns
        title = re.sub(r"\s*[|\-]\s*.*$", "", title)  # Remove channel name suffix
        title = re.sub(r"#\d+\s*", "", title)  # Remove episode numbers
        title = re.sub(r"\[.*?\]", "", title)  # Remove bracketed content
        title = re.sub(r"\(.*?\)", "", title)  # Remove parenthetical content

        title = title.strip()

        if not title:
            # Generate from content
            if paragraphs:
                first_sent = re.split(r"[.!?]+", paragraphs[0])[0]
                title = first_sent[:50] + "..." if len(first_sent) > 50 else first_sent

        return title.title() if title else "Blog Post"

    def _format_duration(self, seconds: int) -> str:
        """Format duration in human-readable format."""
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        if hours > 0:
            return f"{hours}h {minutes}m"
        elif minutes > 0:
            return f"{minutes}m {secs}s"
        else:
            return f"{secs}s"
