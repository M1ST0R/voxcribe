"""Unit tests for temporary Telegram voice downloads."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from bot import MAX_VOICE_FILE_SIZE, download_voice_file


class FakeBot:
    def __init__(
        self,
        payload: bytes = b"OggSsample",
        reported_size: int | None = None,
        file_path: str | None = "voice/file.oga",
    ) -> None:
        self.payload = payload
        self.reported_size = len(payload) if reported_size is None else reported_size
        self.file_path = file_path
        self.requested_file_id = None
        self.requested_file_path = None
        self.get_file_calls = 0
        self.download_error = None

    async def get_file(self, file_id: str):
        self.get_file_calls += 1
        self.requested_file_id = file_id
        return SimpleNamespace(file_path=self.file_path, file_size=self.reported_size)

    async def download_file(self, file_path: str, destination: Path) -> None:
        self.requested_file_path = file_path
        if self.download_error is not None:
            raise self.download_error
        destination.write_bytes(self.payload)


class TemporaryDirectoryTracker:
    def __init__(self) -> None:
        self.created_paths: list[Path] = []
        self.original = tempfile.TemporaryDirectory

    def factory(self, *args, **kwargs):
        return self.TrackedDirectory(self, *args, **kwargs)

    class TrackedDirectory:
        def __init__(self, tracker, *args, **kwargs) -> None:
            self.tracker = tracker
            self.inner = tracker.original(*args, **kwargs)

        def __enter__(self) -> str:
            path = Path(self.inner.__enter__())
            self.tracker.created_paths.append(path)
            return str(path)

        def __exit__(self, exc_type, exc_value, traceback):
            return self.inner.__exit__(exc_type, exc_value, traceback)


class DownloadVoiceFileTests(unittest.IsolatedAsyncioTestCase):
    async def run_with_tracked_tempdir(self, coroutine):
        tracker = TemporaryDirectoryTracker()
        try:
            with patch("bot.tempfile.TemporaryDirectory", tracker.factory):
                result = await coroutine
        except Exception as error:
            return None, tracker.created_paths, error
        return result, tracker.created_paths, None

    async def test_downloads_and_validates_voice_then_cleans_temp_dir(self):
        bot = FakeBot()
        voice = SimpleNamespace(file_id="telegram-file-id", file_size=10)

        size, paths, error = await self.run_with_tracked_tempdir(
            download_voice_file(bot, voice)
        )

        self.assertIsNone(error)
        self.assertEqual(size, 10)
        self.assertEqual(bot.requested_file_id, "telegram-file-id")
        self.assertEqual(bot.requested_file_path, "voice/file.oga")
        self.assertEqual(len(paths), 1)
        self.assertFalse(paths[0].exists())

    async def test_rejects_empty_file_and_still_cleans_temp_dir(self):
        bot = FakeBot(payload=b"")
        voice = SimpleNamespace(file_id="id", file_size=0)

        _, paths, error = await self.run_with_tracked_tempdir(
            download_voice_file(bot, voice)
        )

        self.assertIsInstance(error, OSError)
        self.assertFalse(paths[0].exists())

    async def test_rejects_non_ogg_file_and_still_cleans_temp_dir(self):
        bot = FakeBot(payload=b"NOPEsample")
        voice = SimpleNamespace(file_id="id", file_size=len(bot.payload))

        _, paths, error = await self.run_with_tracked_tempdir(
            download_voice_file(bot, voice)
        )

        self.assertIsInstance(error, ValueError)
        self.assertFalse(paths[0].exists())

    async def test_rejects_size_mismatch_and_still_cleans_temp_dir(self):
        bot = FakeBot(payload=b"OggSsample", reported_size=99)
        voice = SimpleNamespace(file_id="id", file_size=len(bot.payload))

        _, paths, error = await self.run_with_tracked_tempdir(
            download_voice_file(bot, voice)
        )

        self.assertIsInstance(error, OSError)
        self.assertFalse(paths[0].exists())

    async def test_rejects_missing_telegram_file_path(self):
        bot = FakeBot(file_path=None)
        voice = SimpleNamespace(file_id="id", file_size=10)

        _, paths, error = await self.run_with_tracked_tempdir(
            download_voice_file(bot, voice)
        )

        self.assertIsInstance(error, OSError)
        self.assertEqual(paths, [])

    async def test_rejects_file_that_was_not_created_and_cleans_temp_dir(self):
        bot = FakeBot()

        async def do_not_write_file(file_path, destination):
            bot.requested_file_path = file_path

        bot.download_file = do_not_write_file
        voice = SimpleNamespace(file_id="id", file_size=len(bot.payload))

        _, paths, error = await self.run_with_tracked_tempdir(
            download_voice_file(bot, voice)
        )

        self.assertIsInstance(error, OSError)
        self.assertFalse(paths[0].exists())

    async def test_rejects_declared_oversize_before_requesting_file(self):
        bot = FakeBot()
        voice = SimpleNamespace(
            file_id="id",
            file_size=MAX_VOICE_FILE_SIZE + 1,
        )

        _, _, error = await self.run_with_tracked_tempdir(
            download_voice_file(bot, voice)
        )

        self.assertIsInstance(error, ValueError)
        self.assertEqual(bot.get_file_calls, 0)

    async def test_cleans_temp_dir_when_download_raises(self):
        bot = FakeBot()
        bot.download_error = OSError("simulated disk/network failure")
        voice = SimpleNamespace(file_id="id", file_size=len(bot.payload))

        _, paths, error = await self.run_with_tracked_tempdir(
            download_voice_file(bot, voice)
        )

        self.assertIsInstance(error, OSError)
        self.assertFalse(paths[0].exists())


if __name__ == "__main__":
    unittest.main()
