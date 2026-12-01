import asyncio
import concurrent.futures
import re
from pathlib import Path

from app.core.config import get_settings

_UNSAFE_NAME_CHARACTERS = re.compile(r"[^A-Za-z0-9._-]+")


class Local_File:
    def __init__(self, storage_root: Path | None = None) -> None:
        configured_root = storage_root or get_settings().storage_root
        self.storage_root = configured_root.expanduser().resolve()

    @staticmethod
    def sanitize_name(value: str) -> str:
        safe_name = _UNSAFE_NAME_CHARACTERS.sub(
            "_",
            value.replace("@", "-").replace("\\", "/").rsplit("/", 1)[-1],
        ).strip(" .-_")
        if not safe_name or safe_name in {".", ".."}:
            raise ValueError("A non-empty file or directory name is required")
        return safe_name[:120]

    def resolve_path(self, path: str | Path) -> Path:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.storage_root / candidate
        resolved = candidate.resolve()
        if resolved == self.storage_root or not resolved.is_relative_to(self.storage_root):
            raise ValueError("File paths must remain under the configured storage root")
        return resolved

    def user_directory(self, email: str) -> Path:
        return self.resolve_path(self.sanitize_name(email))

    def file_path(self, email: str, file_name: str) -> Path:
        return self.resolve_path(
            self.user_directory(email) / self.sanitize_name(file_name),
        )

    def write(self, path: str | Path, content: bytes | bytearray | memoryview | object) -> Path:
        target = self.resolve_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, (bytes, bytearray, memoryview)):
            data = bytes(content)
        else:
            reader = getattr(content, "read", None)
            if not callable(reader):
                raise TypeError("Content must be bytes or provide a read() method")
            read_result = reader()
            if hasattr(read_result, "__await__"):
                try:
                    asyncio.get_running_loop()
                except RuntimeError:
                    data = asyncio.run(read_result)
                else:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                        data = pool.submit(asyncio.run, read_result).result()
            else:
                data = read_result
            if not isinstance(data, (bytes, bytearray, memoryview)):
                raise TypeError("read() must return bytes")
            data = bytes(data)

        target.write_bytes(data)
        return target

    def read(self, path: str | Path) -> bytes:
        return self.resolve_path(path).read_bytes()

    def rename(self, source: str | Path, destination: str | Path) -> Path:
        source_path = self.resolve_path(source)
        destination_path = self.resolve_path(destination)
        if source_path == destination_path:
            raise ValueError("Source and destination paths must differ")
        if destination_path.exists() or destination_path.is_symlink():
            raise FileExistsError(destination_path)
        if not source_path.is_file():
            raise FileNotFoundError(source_path)

        destination_path.parent.mkdir(parents=True, exist_ok=True)
        source_path.rename(destination_path)
        return destination_path

    def delete(self, path: str | Path) -> None:
        self.resolve_path(path).unlink(missing_ok=True)
