"""Private, bounded browser archive staging and streaming downloads."""

import asyncio
import os
import re
import shutil
import stat
import time
from contextlib import ExitStack
from pathlib import Path
from uuid import uuid4

from .checkpoint_files import read_json, sync_directory, write_json
from .config import Config
from .transfer import CHUNK

TTL = 24 * 3600
MAX_TRANSFERS = 20


class UploadError(ValueError):
    """A browser upload failed validation or exceeded a resource limit."""


def folder(config: Config) -> Path:
    path = config.state_dir / "web-transfers"
    path.mkdir(mode=0o700, exist_ok=True)
    if path.is_symlink():
        raise ValueError("Transfer directory cannot be a symlink")
    return path


def archive(config: Config, transfer_id: str) -> Path:
    if not isinstance(transfer_id, str) or not re.fullmatch(
        r"[0-9a-f]{32}", transfer_id
    ):
        raise ValueError("Invalid transfer ID")
    return folder(config) / (transfer_id + ".bsmcheckpoint")


def publish(config: Config, transfer_id: str, direction: str) -> dict:
    path = archive(config, transfer_id)
    report = {
        "id": transfer_id,
        "direction": direction,
        "bytes": path.stat().st_size,
        "created_at": time.time(),
        "expires_at": time.time() + TTL,
    }
    write_json(path.with_suffix(".json"), report)
    return report


def resolve(config: Config, transfer_id: str, direction: str) -> Path:
    path = archive(config, transfer_id)
    report = read_json(path.with_suffix(".json"))
    info = path.lstat()
    if (
        report.get("direction") != direction
        or report.get("expires_at", 0) <= time.time()
        or not stat.S_ISREG(info.st_mode)
    ):
        raise ValueError("Transfer is unavailable or expired")
    return path


def listing(config: Config) -> list[dict]:
    return sorted(
        (
            read_json(path)
            for path in folder(config).glob("*.json")
            if re.fullmatch(r"[0-9a-f]{32}\.json", path.name)
        ),
        key=lambda item: item["created_at"],
        reverse=True,
    )


def remove(config: Config, transfer_id: str) -> None:
    path = archive(config, transfer_id)
    path.unlink(missing_ok=True)
    path.with_suffix(".json").unlink(missing_ok=True)
    sync_directory(path.parent)


async def file_io(operation, *args, **kwargs):
    """Finish an in-flight file operation before cancellation can close its stream."""
    task = asyncio.create_task(asyncio.to_thread(operation, *args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        await asyncio.gather(task, return_exceptions=True)
        raise


def prepare_upload(config: Config) -> tuple[Path, int]:
    base = folder(config)
    for path in base.iterdir():
        if (
            path.is_file()
            and not path.is_symlink()
            and time.time() - path.stat().st_mtime > TTL
        ):
            path.unlink()
    used = sum(path.stat().st_size for path in base.glob("*.bsmcheckpoint"))
    if (
        len(list(base.glob("*.bsmcheckpoint"))) >= MAX_TRANSFERS
        or used >= config.web_transfer_limit * 2
    ):
        raise UploadError("Delete staged transfers before uploading more archives")
    return base, used


def open_stream(
    files: ExitStack, path: Path, flags: int, mode: str, *, remove_partial=False
):
    descriptor = os.open(path, flags | os.O_NOFOLLOW, 0o600)
    if remove_partial:
        files.callback(path.with_suffix(".json").unlink, missing_ok=True)
        files.callback(path.unlink, missing_ok=True)
    try:
        stream = os.fdopen(descriptor, mode)
    except BaseException:
        os.close(descriptor)
        raise
    return files.enter_context(stream)


def write_block(stream, base: Path, block: bytes) -> None:
    if shutil.disk_usage(base).free < len(block) + 64 * 1024**2:
        raise UploadError("Insufficient free space for upload")
    stream.write(block)


def flush_upload(stream) -> None:
    stream.flush()
    os.fsync(stream.fileno())


async def upload(config: Config, headers: dict, receive) -> dict:
    """Receive an archive incrementally; no filename or path comes from the client."""
    if headers.get("content-type") != "application/octet-stream":
        raise UploadError("Upload a checkpoint archive as application/octet-stream")
    length = headers.get("content-length")
    if length is not None and (
        not length.isascii()
        or not length.isdecimal()
        or int(length) > config.web_transfer_limit
    ):
        raise UploadError("Upload exceeds the configured byte limit")
    base, used = await asyncio.to_thread(prepare_upload, config)
    transfer_id = uuid4().hex
    path = base / (transfer_id + ".bsmcheckpoint")
    count = 0
    deadline = time.monotonic() + 900
    files = ExitStack()
    try:
        stream = await file_io(
            open_stream,
            files,
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            "wb",
            remove_partial=True,
        )
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise UploadError("Upload deadline exceeded")
                message = await asyncio.wait_for(receive(), min(30, remaining))
                if message["type"] == "http.disconnect":
                    raise UploadError("Upload disconnected")
                block = message.get("body", b"")
                count += len(block)
                if (
                    count > config.web_transfer_limit
                    or used + count > config.web_transfer_limit * 2
                ):
                    raise UploadError("Upload exceeds the configured byte limit")
                await file_io(write_block, stream, base, block)
                if not message.get("more_body"):
                    break
            if not count or (length is not None and count != int(length)):
                raise UploadError("Empty or incomplete archive upload")
            await file_io(flush_upload, stream)
        finally:
            await file_io(stream.close)
        report = await file_io(publish, config, transfer_id, "upload")
        files.pop_all()
        return report
    finally:
        await file_io(files.close)


async def download(config: Config, transfer_id: str, send, security: list) -> None:
    path = await asyncio.to_thread(resolve, config, transfer_id, "download")
    files = ExitStack()
    try:
        stream = await file_io(open_stream, files, path, os.O_RDONLY, "rb")
        size = await file_io(lambda: os.fstat(stream.fileno()).st_size)
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    *security,
                    (b"content-type", b"application/octet-stream"),
                    (
                        b"content-length",
                        str(size).encode(),
                    ),
                    (
                        b"content-disposition",
                        (
                            'attachment; filename="' + transfer_id + '.bsmcheckpoint"'
                        ).encode(),
                    ),
                ],
            }
        )
        while block := await file_io(stream.read, CHUNK):
            await send({"type": "http.response.body", "body": block, "more_body": True})
        await send({"type": "http.response.body", "body": b""})
    finally:
        await file_io(files.close)
