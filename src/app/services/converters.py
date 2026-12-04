import logging
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable
from uuid import uuid4

from app.services.local_file import Local_File

logger = logging.getLogger(__name__)


class ConversionError(RuntimeError):
    pass


class _Converter:
    def __init__(
        self,
        file_path: str | Path | Local_File | None = None,
        file_store: Local_File | None = None,
    ) -> None:
        if isinstance(file_path, Local_File) and file_store is None:
            file_store = file_path
        self.file_path = (
            Path(file_path)
            if isinstance(file_path, (str, Path))
            else None
        )
        self.file_store = file_store or Local_File()

    def _source(
        self,
        source: str | Path | None,
        source_format: str,
    ) -> str | Path:
        source_path = source if source is not None else self.file_path
        if source_path is None:
            raise TypeError(f"{source_format.upper()} source file is required")
        return source_path

    def _paths(
        self,
        source: str | Path,
        destination: str | Path | None,
        *,
        source_format: str,
        destination_format: str,
    ) -> tuple[Path, Path, Path]:
        source_path = self.file_store.resolve_path(source)
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        if source_path.suffix.lower() != f".{source_format}":
            raise ValueError(f"Expected a .{source_format} source file")
        if source_path.stat().st_size == 0:
            raise ConversionError("Cannot convert an empty resume")

        destination_path = self.file_store.resolve_path(
            destination
            if destination is not None
            else source_path.with_suffix(f".{destination_format}"),
        )
        if destination_path == source_path:
            raise ValueError("Source and destination paths must differ")
        if destination_path.exists() or destination_path.is_symlink():
            raise FileExistsError(destination_path)
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = destination_path.with_name(
            f".{destination_path.stem}.{uuid4().hex}.tmp{destination_path.suffix}",
        )
        return source_path, destination_path, temporary_path

    def _run(
        self,
        operation: Callable[[Path], None],
        temporary_path: Path,
        destination_path: Path,
        description: str,
    ) -> Path:
        try:
            operation(temporary_path)
            if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
                raise ConversionError(f"{description} produced no output")
            return self.file_store.rename(temporary_path, destination_path)
        except Exception as exc:
            self.file_store.delete(temporary_path)
            if isinstance(exc, ConversionError):
                raise
            logger.exception("%s conversion failed", description)
            raise ConversionError(f"{description} conversion failed") from exc


class PDF_Converter(_Converter):
    def to_docx(
        self,
        source: str | Path | None = None,
        destination: str | Path | None = None,
    ) -> Path:
        source = self._source(source, "pdf")
        source_path, destination_path, temporary_path = self._paths(
            source,
            destination,
            source_format="pdf",
            destination_format="docx",
        )

        def convert(target: Path) -> None:
            from pdf2docx import Converter

            converter = Converter(str(source_path))
            try:
                converter.convert(str(target))
            finally:
                converter.close()

        return self._run(
            convert,
            temporary_path,
            destination_path,
            "PDF to DOCX",
        )

    def to_md(
        self,
        source: str | Path | None = None,
        destination: str | Path | None = None,
    ) -> Path:
        source = self._source(source, "pdf")
        source_path, destination_path, temporary_path = self._paths(
            source,
            destination,
            source_format="pdf",
            destination_format="md",
        )

        def convert(target: Path) -> None:
            import pymupdf4llm

            markdown_text = pymupdf4llm.to_markdown(str(source_path))
            self.file_store.write(target, markdown_text.encode("utf-8"))

        return self._run(
            convert,
            temporary_path,
            destination_path,
            "PDF to Markdown",
        )


class Docx_Converter(_Converter):
    def to_pdf(
        self,
        source: str | Path | None = None,
        destination: str | Path | None = None,
    ) -> Path:
        source = self._source(source, "docx")
        source_path, destination_path, temporary_path = self._paths(
            source,
            destination,
            source_format="docx",
            destination_format="pdf",
        )

        def convert(target: Path) -> None:
            executable = shutil.which("libreoffice") or shutil.which("soffice")
            if executable is None:
                raise ConversionError("LibreOffice is required for DOCX to PDF conversion")

            with tempfile.TemporaryDirectory(
                dir=destination_path.parent,
                prefix=".libreoffice-",
            ) as output_directory:
                profile_path = Path(output_directory) / "profile"
                output_dir = Path(output_directory) / "output"
                output_dir.mkdir()
                subprocess.run(
                    [
                        executable,
                        "--headless",
                        "--nologo",
                        "--nodefault",
                        "--nolockcheck",
                        "--norestore",
                        f"-env:UserInstallation={profile_path.as_uri()}",
                        "--convert-to",
                        "pdf",
                        "--outdir",
                        str(output_dir),
                        str(source_path),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                generated_pdf = output_dir / f"{source_path.stem}.pdf"
                if not generated_pdf.is_file():
                    raise ConversionError("LibreOffice did not produce a PDF")
                self.file_store.rename(generated_pdf, target)

        return self._run(
            convert,
            temporary_path,
            destination_path,
            "DOCX to PDF",
        )

    def to_md(
        self,
        source: str | Path | None = None,
        destination: str | Path | None = None,
    ) -> Path:
        source = self._source(source, "docx")
        source_path, destination_path, temporary_path = self._paths(
            source,
            destination,
            source_format="docx",
            destination_format="md",
        )

        def convert(target: Path) -> None:
            import pypandoc

            pypandoc.convert_file(
                source_path,
                to="markdown",
                format="docx",
                outputfile=target,
                sandbox=True,
            )

        return self._run(
            convert,
            temporary_path,
            destination_path,
            "DOCX to Markdown",
        )


class MD_Converter(_Converter):
    def to_pdf(
        self,
        source: str | Path | None = None,
        destination: str | Path | None = None,
    ) -> Path:
        source = self._source(source, "md")
        source_path, destination_path, temporary_path = self._paths(
            source,
            destination,
            source_format="md",
            destination_format="pdf",
        )

        def convert(target: Path) -> None:
            import markdown
            from weasyprint import HTML

            markdown_text = source_path.read_text(encoding="utf-8")
            html_body = markdown.markdown(
                markdown_text,
                extensions=["fenced_code", "tables"],
            )

            def deny_external_resources(*_: str) -> dict[str, str]:
                raise ValueError("External resources are disabled during conversion")

            HTML(
                string=f"<html><body>{html_body}</body></html>",
                url_fetcher=deny_external_resources,
            ).write_pdf(target)

        return self._run(
            convert,
            temporary_path,
            destination_path,
            "Markdown to PDF",
        )

    def to_docx(
        self,
        source: str | Path | None = None,
        destination: str | Path | None = None,
    ) -> Path:
        source = self._source(source, "md")
        source_path, destination_path, temporary_path = self._paths(
            source,
            destination,
            source_format="md",
            destination_format="docx",
        )

        def convert(target: Path) -> None:
            import pypandoc

            pypandoc.convert_file(
                source_path,
                to="docx",
                format="markdown",
                outputfile=target,
                sandbox=True,
            )

        return self._run(
            convert,
            temporary_path,
            destination_path,
            "Markdown to DOCX",
        )


def convert_to_all_formats(
    source: str | Path,
    file_store: Local_File | None = None,
) -> dict[str, Path]:
    storage = file_store or Local_File()
    source_path = storage.resolve_path(source)
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    if source_path.stat().st_size == 0:
        raise ConversionError("Cannot convert an empty resume")

    source_format = source_path.suffix.lower().lstrip(".")
    if source_format not in {"pdf", "docx", "md"}:
        raise ValueError("Resume format must be PDF, DOCX, or Markdown")

    destinations = {
        file_format: source_path.with_suffix(f".{file_format}")
        for file_format in ("pdf", "docx", "md")
    }
    destinations[source_format] = source_path
    for file_format, destination in destinations.items():
        if file_format != source_format and (
            destination.exists() or destination.is_symlink()
        ):
            raise FileExistsError(destination)

    converters = {
        "pdf": PDF_Converter(storage),
        "docx": Docx_Converter(storage),
        "md": MD_Converter(storage),
    }
    conversion_methods = {
        "pdf": {
            "docx": converters["pdf"].to_docx,
            "md": converters["pdf"].to_md,
        },
        "docx": {
            "pdf": converters["docx"].to_pdf,
            "md": converters["docx"].to_md,
        },
        "md": {
            "pdf": converters["md"].to_pdf,
            "docx": converters["md"].to_docx,
        },
    }

    created: list[Path] = []
    try:
        for destination_format, convert in conversion_methods[source_format].items():
            created.append(convert(source_path, destinations[destination_format]))
    except Exception:
        for path in created:
            storage.delete(path)
        raise

    return destinations
