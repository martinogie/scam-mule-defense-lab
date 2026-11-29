"""The download helper: guarded, recorded, cached, never half-written. Runs fully offline."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from intel.download import (
    SourceRecord,
    download,
    find_cached,
    https_chunks,
    receipt_path,
    sha256_of,
)
from scamsim.schedule_guard import CHICAGO, QuietWindowError

URL = "https://example.org/data/complaints.csv"
LICENCE = "Public domain (US government work)"
TUESDAY = datetime(2026, 12, 1, 9, 0, tzinfo=CHICAGO)  # outside every quiet window
MONDAY_MORNING = datetime(2026, 11, 30, 9, 0, tzinfo=CHICAGO)  # Bank Health's window


class FakeInternet:
    """Stands in for the network: serves fixed bytes and counts how often it was asked."""

    def __init__(self, body: bytes = b"id,story\n1,hello\n") -> None:
        self.body = body
        self.calls: list[str] = []

    def __call__(self, url: str) -> Iterator[bytes]:
        self.calls.append(url)
        yield self.body[:5]
        yield self.body[5:]


def test_downloads_into_dated_folder_with_a_receipt(tmp_path: Path) -> None:
    net = FakeInternet()
    record = download(
        "cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net
    )

    saved = tmp_path / "raw" / "cfpb" / "2026-12-01" / "complaints.csv"
    assert saved.read_bytes() == net.body
    assert record.file == "raw/cfpb/2026-12-01/complaints.csv"
    assert record.sha256 == hashlib.sha256(net.body).hexdigest()
    assert record.size_bytes == len(net.body)
    assert record.licence == LICENCE
    assert record.url == URL
    assert record.retrieved_at == "2026-12-01T15:00:00+00:00"  # 09:00 Chicago = 15:00 UTC
    # The receipt on disk says the same thing.
    assert SourceRecord.from_json(receipt_path(saved).read_text(encoding="utf-8")) == record


def test_second_call_reuses_the_intact_copy(tmp_path: Path) -> None:
    net = FakeInternet()
    first = download(
        "cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net
    )
    again = download(
        "cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net
    )
    assert again == first
    assert len(net.calls) == 1  # the network was used once


def test_refresh_downloads_again(tmp_path: Path) -> None:
    net = FakeInternet()
    download("cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net)
    download(
        "cfpb",
        URL,
        "complaints.csv",
        LICENCE,
        data_dir=tmp_path,
        now=TUESDAY,
        fetch=net,
        refresh=True,
    )
    assert len(net.calls) == 2


def test_a_damaged_copy_is_not_trusted(tmp_path: Path) -> None:
    net = FakeInternet()
    record = download(
        "cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net
    )
    (tmp_path / record.file).write_bytes(b"tampered")
    assert find_cached("cfpb", URL, "complaints.csv", tmp_path) is None
    fresh = download(
        "cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net
    )
    assert len(net.calls) == 2
    assert sha256_of(tmp_path / fresh.file) == fresh.sha256


def test_a_different_url_is_a_different_download(tmp_path: Path) -> None:
    net = FakeInternet()
    download("cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net)
    other = URL.replace("complaints", "complaints-2025")
    download("cfpb", other, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net)
    assert net.calls == [URL, other]


def test_the_newest_intact_copy_wins(tmp_path: Path) -> None:
    net = FakeInternet()
    download("cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net)
    thursday = datetime(2026, 12, 3, 9, 0, tzinfo=CHICAGO)
    newer = download(
        "cfpb",
        URL,
        "complaints.csv",
        LICENCE,
        data_dir=tmp_path,
        now=thursday,
        fetch=net,
        refresh=True,
    )
    assert find_cached("cfpb", URL, "complaints.csv", tmp_path) == newer


def test_quiet_window_stops_a_download_politely(tmp_path: Path) -> None:
    net = FakeInternet()
    with pytest.raises(QuietWindowError, match="Bank Health"):
        download(
            "cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=MONDAY_MORNING, fetch=net
        )
    assert net.calls == []  # nothing was fetched
    assert not (tmp_path / "raw").exists()  # nothing was written


def test_quiet_window_still_allows_a_cached_copy(tmp_path: Path) -> None:
    """Reading a file already on disk isn't heavy work, so it's fine during a quiet window."""
    net = FakeInternet()
    first = download(
        "cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=TUESDAY, fetch=net
    )
    cached = download(
        "cfpb", URL, "complaints.csv", LICENCE, data_dir=tmp_path, now=MONDAY_MORNING, fetch=net
    )
    assert cached == first
    assert len(net.calls) == 1


def test_a_broken_connection_leaves_nothing_behind(tmp_path: Path) -> None:
    def drops_halfway(url: str) -> Iterator[bytes]:
        yield b"id,story\n"
        raise ConnectionError("connection reset")

    with pytest.raises(ConnectionError):
        download(
            "cfpb",
            URL,
            "complaints.csv",
            LICENCE,
            data_dir=tmp_path,
            now=TUESDAY,
            fetch=drops_halfway,
        )
    folder = tmp_path / "raw" / "cfpb" / "2026-12-01"
    assert list(folder.iterdir()) == []  # no file, no .part, no receipt


@pytest.mark.parametrize(
    ("source", "filename", "licence"),
    [
        ("CFPB", "complaints.csv", LICENCE),  # upper case source
        ("../etc", "complaints.csv", LICENCE),  # escapes the data folder
        ("cfpb", "../complaints.csv", LICENCE),
        ("cfpb", "sub/complaints.csv", LICENCE),
        ("cfpb", "complaints..csv", LICENCE),
        ("cfpb", "complaints.csv", "   "),  # no licence written down
    ],
)
def test_unsafe_names_and_missing_licences_are_refused(
    tmp_path: Path, source: str, filename: str, licence: str
) -> None:
    with pytest.raises(ValueError, match=r"source name|file name|licence"):
        download(
            source, URL, filename, licence, data_dir=tmp_path, now=TUESDAY, fetch=FakeInternet()
        )


def test_https_chunks_refuses_anything_but_https() -> None:
    with pytest.raises(ValueError, match="refusing http scheme"):
        next(https_chunks("http://example.org/file.csv"))
    with pytest.raises(ValueError, match="refusing file scheme"):
        next(https_chunks("file:///etc/passwd"))


def test_https_chunks_streams_a_real_file(tmp_path: Path) -> None:
    """Exercise the real urllib code path without the internet, via a local file:// URL."""
    source = tmp_path / "big.bin"
    body = bytes(range(256)) * 9000  # about 2.3 MB: more than one 1 MB chunk
    source.write_bytes(body)
    chunks = list(https_chunks(source.as_uri(), allowed_schemes=("file",)))
    assert len(chunks) == 3
    assert b"".join(chunks) == body


def test_https_chunks_sends_generic_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    """A generic user-agent (nothing about the owner) plus Accept, which some servers require."""
    import io
    import urllib.request

    seen: dict[str, str] = {}

    def fake_urlopen(request: urllib.request.Request, timeout: int) -> io.BytesIO:
        seen.update({k.lower(): v for k, v in request.header_items()})
        return io.BytesIO(b"ok")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    assert b"".join(https_chunks("https://example.org/file.csv")) == b"ok"
    assert seen == {"user-agent": "public-data-downloader/1.0", "accept": "*/*"}


# --- Files downloaded by hand ------------------------------------------------------------------


def test_register_by_hand_files_the_copy_with_a_receipt(tmp_path: Path) -> None:
    from intel.download import register_by_hand

    saved = tmp_path / "Downloads" / "data-book-2025.pdf"
    saved.parent.mkdir()
    saved.write_bytes(b"%PDF-1.4 fake")
    data = tmp_path / "data"
    record = register_by_hand(
        "ftc", saved, "https://www.ftc.gov/x.pdf", LICENCE, data_dir=data, now=TUESDAY
    )
    assert record.method == "by hand"
    assert record.file == "raw/ftc/2026-12-01/data-book-2025.pdf"
    assert (data / record.file).read_bytes() == b"%PDF-1.4 fake"
    assert record.sha256 == hashlib.sha256(b"%PDF-1.4 fake").hexdigest()
    assert (
        SourceRecord.from_json(receipt_path(data / record.file).read_text(encoding="utf-8"))
        == record
    )
    # Registering the same file again returns the same receipt, without a second copy.
    thursday = datetime(2026, 12, 3, 9, 0, tzinfo=CHICAGO)
    assert (
        register_by_hand(
            "ftc", saved, "https://www.ftc.gov/x.pdf", LICENCE, data_dir=data, now=thursday
        )
        == record
    )


def test_register_by_hand_refuses_bad_input(tmp_path: Path) -> None:
    from intel.download import register_by_hand

    good = tmp_path / "file.pdf"
    good.write_bytes(b"x")
    spaced = tmp_path / "my file.pdf"
    spaced.write_bytes(b"x")
    with pytest.raises(ValueError, match="source name"):
        register_by_hand("FTC", good, "https://x", LICENCE, data_dir=tmp_path)
    with pytest.raises(ValueError, match="file name"):
        register_by_hand("ftc", spaced, "https://x", LICENCE, data_dir=tmp_path)
    with pytest.raises(ValueError, match="licence"):
        register_by_hand("ftc", good, "https://x", " ", data_dir=tmp_path)
    with pytest.raises(FileNotFoundError):
        register_by_hand("ftc", tmp_path / "missing.pdf", "https://x", LICENCE, data_dir=tmp_path)


def test_old_receipts_without_a_method_still_load() -> None:
    fields = {"file": "a", "licence": "l", "retrieved_at": "t", "sha256": "s", "size_bytes": 1}
    old = json.dumps({**fields, "source": "x", "url": "u"})  # written before "method" existed
    assert SourceRecord.from_json(old).method == "script"


def test_a_changed_hand_file_gets_a_new_copy_and_keeps_the_old(tmp_path: Path) -> None:
    """E.g. the FTC republishes a corrected PDF under the same name."""
    from intel.download import register_by_hand

    saved = tmp_path / "data-book.pdf"
    data = tmp_path / "data"
    saved.write_bytes(b"first version")
    first = register_by_hand(
        "ftc", saved, "https://www.ftc.gov/x.pdf", LICENCE, data_dir=data, now=TUESDAY
    )
    saved.write_bytes(b"corrected version")
    thursday = datetime(2026, 12, 3, 9, 0, tzinfo=CHICAGO)
    second = register_by_hand(
        "ftc", saved, "https://www.ftc.gov/x.pdf", LICENCE, data_dir=data, now=thursday
    )
    assert second.sha256 != first.sha256
    assert (data / first.file).read_bytes() == b"first version"  # the old copy is kept
    assert (data / second.file).read_bytes() == b"corrected version"
