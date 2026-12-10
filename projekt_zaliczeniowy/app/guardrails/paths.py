"""Sanitacja ścieżek: dostęp wyłącznie do plików wewnątrz katalogu dokumentacji."""
from __future__ import annotations

from pathlib import Path, PurePosixPath

from app.tools.errors import SecurityBlocked


def safe_resolve(base_dir: Path, user_path: str, allowed_ext: tuple[str, ...]) -> Path:
    if "\x00" in user_path or "\\" in user_path:
        raise SecurityBlocked("niedozwolone znaki w ścieżce")
    pure = PurePosixPath(user_path)
    if pure.is_absolute() or user_path.startswith("~"):
        raise SecurityBlocked("ścieżki absolutne są zabronione")
    if any(part in ("..", "") for part in pure.parts) or ".." in user_path:
        raise SecurityBlocked("wychodzenie poza katalog dokumentacji jest zabronione")
    if any(part.startswith(".") for part in pure.parts):
        raise SecurityBlocked("pliki ukryte są niedostępne")
    if pure.suffix.lower() not in allowed_ext:
        raise SecurityBlocked(f"dozwolone rozszerzenia: {', '.join(allowed_ext)}")

    base = base_dir.resolve()
    # resolve() rozwija symlinki, więc link wskazujący poza katalog też zostanie zablokowany
    target = (base / pure).resolve()
    if not target.is_relative_to(base):
        raise SecurityBlocked("ścieżka wskazuje poza katalog dokumentacji")
    return target
