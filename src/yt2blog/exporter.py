"""Export system for Markdown, HTML, and PDF output formats."""

import re
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader


class Exporter:
    """Export generated content to various file formats."""

    def __init__(self, templates_dir: Optional[Path] = None):
        """Initialize the exporter.

        Args:
            templates_dir: Path to templates directory for HTML wrapper
        """
        if templates_dir is None:
            templates_dir = Path(__file__).parent.parent.parent / "templates"

        self.templates_dir = templates_dir
        self.env = Environment(
            loader=FileSystemLoader(str(templates_dir)),
            autoescape=False,
        )

    def export_markdown(self, content: str, output_path: Path) -> Path:
        """Export content as Markdown file.

        Args:
            content: Markdown content to export
            output_path: Output file path

        Returns:
            Path to the created file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Ensure .md extension
        if output_path.suffix.lower() != ".md":
            output_path = output_path.with_suffix(".md")

        output_path.write_text(content, encoding="utf-8")
        return output_path

    def export_html(
        self,
        content: str,
        output_path: Path,
        title: str = "Blog Post",
    ) -> Path:
        """Export content as styled HTML file.

        Args:
            content: Markdown content to convert and export
            output_path: Output file path
            title: HTML page title

        Returns:
            Path to the created file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Ensure .html extension
        if output_path.suffix.lower() != ".html":
            output_path = output_path.with_suffix(".html")

        # Convert Markdown to HTML
        html_content = self._markdown_to_html(content)

        # Wrap in HTML template
        template = self.env.get_template("html_wrapper.jinja2")
        full_html = template.render(title=title, content=html_content)

        output_path.write_text(full_html, encoding="utf-8")
        return output_path

    def export_pdf(
        self,
        content: str,
        output_path: Path,
        title: str = "Blog Post",
    ) -> Path:
        """Export content as PDF file.

        Requires weasyprint to be installed (pip install weasyprint).

        Args:
            content: Markdown content to convert and export
            output_path: Output file path
            title: PDF document title

        Returns:
            Path to the created file

        Raises:
            ImportError: If weasyprint is not installed
        """
        try:
            from weasyprint import HTML
        except ImportError:
            raise ImportError(
                "weasyprint is required for PDF export. "
                "Install with: pip install weasyprint"
            )

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Ensure .pdf extension
        if output_path.suffix.lower() != ".pdf":
            output_path = output_path.with_suffix(".pdf")

        # Convert Markdown to HTML
        html_content = self._markdown_to_html(content)

        # Wrap in HTML template
        template = self.env.get_template("html_wrapper.jinja2")
        full_html = template.render(title=title, content=html_content)

        # Convert to PDF
        HTML(string=full_html).write_pdf(str(output_path))

        return output_path

    def export_all(
        self,
        content: str,
        output_dir: Path,
        base_name: str,
        title: str = "Blog Post",
        include_pdf: bool = False,
    ) -> dict[str, Path]:
        """Export content in all available formats.

        Args:
            content: Markdown content to export
            output_dir: Output directory
            base_name: Base filename (without extension)
            title: Document title
            include_pdf: Whether to include PDF export

        Returns:
            Dictionary mapping format name to output path
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        results = {}

        # Export Markdown
        md_path = output_dir / f"{base_name}.md"
        results["markdown"] = self.export_markdown(content, md_path)

        # Export HTML
        html_path = output_dir / f"{base_name}.html"
        results["html"] = self.export_html(content, html_path, title)

        # Export PDF if requested
        if include_pdf:
            try:
                pdf_path = output_dir / f"{base_name}.pdf"
                results["pdf"] = self.export_pdf(content, pdf_path, title)
            except ImportError as e:
                # PDF export not available, skip silently
                results["pdf_error"] = str(e)

        return results

    def _markdown_to_html(self, markdown: str) -> str:
        """Convert Markdown to HTML.

        This is a simple implementation that handles common Markdown
        elements. For more complete conversion, consider using a
        library like markdown or mistune.

        Args:
            markdown: Markdown content

        Returns:
            HTML content
        """
        html = markdown

        # Headers
        html = re.sub(r"^###### (.+)$", r"<h6>\1</h6>", html, flags=re.MULTILINE)
        html = re.sub(r"^##### (.+)$", r"<h5>\1</h5>", html, flags=re.MULTILINE)
        html = re.sub(r"^#### (.+)$", r"<h4>\1</h4>", html, flags=re.MULTILINE)
        html = re.sub(r"^### (.+)$", r"<h3>\1</h3>", html, flags=re.MULTILINE)
        html = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)
        html = re.sub(r"^# (.+)$", r"<h1>\1</h1>", html, flags=re.MULTILINE)

        # Bold and italic
        html = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", html)
        html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
        html = re.sub(r"\*(.+?)\*", r"<em>\1</em>", html)

        # Links
        html = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', html)

        # Blockquotes
        blockquote_pattern = r"^> (.+)$"
        html = re.sub(blockquote_pattern, r"<blockquote>\1</blockquote>", html, flags=re.MULTILINE)

        # Horizontal rules
        html = re.sub(r"^---+$", r"<hr>", html, flags=re.MULTILINE)

        # Unordered lists
        html = self._convert_lists(html)

        # Paragraphs - wrap non-tagged lines
        lines = html.split("\n")
        result_lines = []
        in_list = False

        for line in lines:
            stripped = line.strip()
            if not stripped:
                if in_list:
                    result_lines.append("</ul>")
                    in_list = False
                result_lines.append("")
                continue

            # Check if line starts with HTML tag or is part of list
            if stripped.startswith("<") or stripped.startswith("-"):
                if stripped.startswith("- "):
                    if not in_list:
                        result_lines.append("<ul>")
                        in_list = True
                    result_lines.append(f"<li>{stripped[2:]}</li>")
                else:
                    if in_list:
                        result_lines.append("</ul>")
                        in_list = False
                    result_lines.append(line)
            else:
                if in_list:
                    result_lines.append("</ul>")
                    in_list = False
                result_lines.append(f"<p>{line}</p>")

        if in_list:
            result_lines.append("</ul>")

        html = "\n".join(result_lines)

        # Clean up empty paragraphs
        html = re.sub(r"<p>\s*</p>", "", html)

        # Fix nested tags
        html = re.sub(r"<p>(<h[1-6]>)", r"\1", html)
        html = re.sub(r"(</h[1-6]>)</p>", r"\1", html)
        html = re.sub(r"<p>(<ul>)", r"\1", html)
        html = re.sub(r"(</ul>)</p>", r"\1", html)
        html = re.sub(r"<p>(<blockquote>)", r"\1", html)
        html = re.sub(r"(</blockquote>)</p>", r"\1", html)
        html = re.sub(r"<p>(<hr>)</p>", r"\1", html)
        html = re.sub(r"<p>(<hr>)", r"\1", html)

        return html

    def _convert_lists(self, html: str) -> str:
        """Convert Markdown lists to HTML."""
        lines = html.split("\n")
        result = []
        in_list = False

        for line in lines:
            if line.strip().startswith("- "):
                if not in_list:
                    result.append("<ul>")
                    in_list = True
                item = line.strip()[2:]
                result.append(f"<li>{item}</li>")
            else:
                if in_list:
                    result.append("</ul>")
                    in_list = False
                result.append(line)

        if in_list:
            result.append("</ul>")

        return "\n".join(result)


def generate_filename(title: str, format_type: str = "") -> str:
    """Generate a safe filename from a title.

    Args:
        title: Document title
        format_type: Optional format suffix (e.g., 'blog', 'thread')

    Returns:
        Safe filename without extension
    """
    # Remove special characters
    safe_name = re.sub(r"[^\w\s-]", "", title.lower())
    # Replace spaces with underscores
    safe_name = re.sub(r"[\s]+", "_", safe_name)
    # Truncate to reasonable length
    safe_name = safe_name[:50]
    # Remove trailing underscores
    safe_name = safe_name.strip("_")

    if format_type:
        safe_name = f"{safe_name}_{format_type}"

    return safe_name or "output"
