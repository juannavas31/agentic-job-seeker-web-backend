from pathlib import Path

import pytest

from app.services.converters import (
    ConversionError,
    Docx_Converter,
    MD_Converter,
    PDF_Converter,
    convert_to_all_formats,
)
from app.services.local_file import Local_File


def test_local_file_sanitizes_user_paths_and_supports_file_operations(
    tmp_path: Path,
) -> None:
    storage = Local_File(tmp_path / "storage")
    user_directory = storage.user_directory("person@example.test")
    path = storage.file_path("person@example.test", "../../resume.md")

    assert user_directory == tmp_path / "storage" / "person-example.test"
    assert path == user_directory / "resume.md"
    assert storage.write(path, b"resume bytes") == path
    assert storage.read(path) == b"resume bytes"

    backup_path = storage.rename(path, user_directory / "to_delete.md")
    assert not path.exists()
    assert storage.read(backup_path) == b"resume bytes"
    storage.delete(backup_path)
    storage.delete(backup_path)
    assert not backup_path.exists()


def test_local_file_rejects_traversal_and_symlink_escape(tmp_path: Path) -> None:
    storage_root = tmp_path / "storage"
    storage = Local_File(storage_root)
    storage_root.mkdir()
    outside_file = tmp_path / "outside.txt"
    outside_file.write_text("outside", encoding="utf-8")

    with pytest.raises(ValueError, match="under the configured storage root"):
        storage.read("../outside.txt")
    with pytest.raises(ValueError, match="under the configured storage root"):
        storage.read(outside_file)

    symlink = storage_root / "outside-link"
    symlink.symlink_to(outside_file)
    with pytest.raises(ValueError, match="under the configured storage root"):
        storage.read(symlink)


def test_local_file_rename_does_not_replace_an_existing_destination(
    tmp_path: Path,
) -> None:
    storage = Local_File(tmp_path / "storage")
    source = storage.write("source.txt", b"source")
    destination = storage.write("destination.txt", b"destination")

    with pytest.raises(FileExistsError):
        storage.rename(source, destination)

    assert storage.read(source) == b"source"
    assert storage.read(destination) == b"destination"


def test_local_file_write_does_not_replace_existing_content(tmp_path: Path) -> None:
    storage = Local_File(tmp_path / "storage")
    path = storage.write("resume.md", b"existing content")

    with pytest.raises(FileExistsError):
        storage.write(path, b"replacement content")

    assert storage.read(path) == b"existing content"


@pytest.mark.parametrize(
    ("source_format", "expected_methods"),
    [
        ("pdf", ("pdf-to-docx", "pdf-to-md")),
        ("docx", ("docx-to-pdf", "docx-to-md")),
        ("md", ("md-to-pdf", "md-to-docx")),
    ],
)
def test_conversion_pipeline_preserves_source_and_creates_three_formats(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    source_format: str,
    expected_methods: tuple[str, str],
) -> None:
    storage = Local_File(tmp_path / "storage")
    source = storage.write(
        storage.file_path("person@example.test", f"resume.{source_format}"),
        b"uploaded source",
    )
    calls: list[str] = []
    methods = {
        "pdf-to-docx": (PDF_Converter, "to_docx"),
        "pdf-to-md": (PDF_Converter, "to_md"),
        "docx-to-pdf": (Docx_Converter, "to_pdf"),
        "docx-to-md": (Docx_Converter, "to_md"),
        "md-to-pdf": (MD_Converter, "to_pdf"),
        "md-to-docx": (MD_Converter, "to_docx"),
    }

    for label, (converter_type, method_name) in methods.items():
        def fake_conversion(
            converter: PDF_Converter | Docx_Converter | MD_Converter,
            input_path: Path,
            output_path: Path | None = None,
            *,
            method_label: str = label,
        ) -> Path:
            assert input_path == source
            assert output_path is not None
            calls.append(method_label)
            return converter.file_store.write(output_path, b"converted")

        monkeypatch.setattr(converter_type, method_name, fake_conversion)

    formats = convert_to_all_formats(source, storage)

    assert set(formats) == {"pdf", "docx", "md"}
    assert formats[source_format] == source
    assert storage.read(source) == b"uploaded source"
    assert tuple(calls) == expected_methods
    for file_format, converted_path in formats.items():
        if file_format != source_format:
            assert storage.read(converted_path) == b"converted"


def test_conversion_pipeline_removes_partial_outputs_on_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = Local_File(tmp_path / "storage")
    source = storage.write(
        storage.file_path("person@example.test", "resume.pdf"),
        b"uploaded source",
    )

    def create_docx(
        converter: PDF_Converter,
        _: Path,
        output_path: Path | None = None,
    ) -> Path:
        assert output_path is not None
        return converter.file_store.write(output_path, b"converted")

    def fail_markdown(*_: object) -> Path:
        raise ConversionError("conversion failed")

    monkeypatch.setattr(PDF_Converter, "to_docx", create_docx)
    monkeypatch.setattr(PDF_Converter, "to_md", fail_markdown)

    with pytest.raises(ConversionError, match="conversion failed"):
        convert_to_all_formats(source, storage)

    assert storage.read(source) == b"uploaded source"
    assert not source.with_suffix(".docx").exists()


def test_conversion_pipeline_rejects_empty_and_unsupported_sources(
    tmp_path: Path,
) -> None:
    storage = Local_File(tmp_path / "storage")
    empty = storage.write(
        storage.file_path("person@example.test", "empty.pdf"),
        b"",
    )
    unsupported = storage.write(
        storage.file_path("person@example.test", "resume.txt"),
        b"text resume",
    )

    with pytest.raises(ConversionError, match="empty resume"):
        convert_to_all_formats(empty, storage)
    with pytest.raises(ValueError, match="PDF, DOCX, or Markdown"):
        convert_to_all_formats(unsupported, storage)
