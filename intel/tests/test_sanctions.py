"""Sanctions list loader: OFAC SDN + ALT and OpenSanctions targets. Offline, made-up rows."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from intel import sanctions
from scamsim.schedule_guard import CHICAGO

TUESDAY = datetime(2026, 12, 29, 15, 0, tzinfo=CHICAGO)
NIGHT = datetime(2026, 12, 29, 2, 0, tzinfo=CHICAGO)

# The layout of OFAC's files (no header; "-0-" means empty); the names are invented.
SDN = (
    '10,"EXAMPLE TRADING CO.",-0- ,"SDGT",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- \n'
    '11,"DOE, John",individual,"SDGT",-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,-0- ,'
    '"DOB 10 Dec 1970; alt. DOB 1971; POB Nowhere; Passport 1984123."\n'
    '12,"SEA STAR",vessel,"IRAN",-0- ,-0- ,"Tanker",-0- ,-0- ,-0- ,-0- ,-0- \n'
    "\x1a\n"
)
ALT = (
    '10,1,"aka","EXAMPLE TRADERS",-0- \n'
    '11,2,"aka","DOE, Jon",-0- \n'
    '12,3,"aka","STAR OF THE SEA",-0- \n'
)
ADD = (
    '10,1,"1 Example Street","Example City","Cuba",-0- \n'
    '10,2,"2 Other Road","Miami, FL","United States",-0- \n'
    '11,3,-0- ,-0- ,"Cuba",-0- \n'
)
OPENSANCTIONS = (
    '"id","schema","name","aliases","birth_date","countries","addresses","identifiers",'
    '"sanctions","phones","emails","program_ids","dataset","first_seen","last_seen","last_change"\n'
    '"NK-1","Person","Ivan Petrov","Иван Петров;IVAN PETROV;Ivan Petroff","1960-01-01","ru",'
    '"","","","","","EU-RUS","EU","","",""\n'
    '"NK-2","Company","Example Holdings","","","ae","","","","","","","OFAC","","",""\n'
    '"NK-3","Vessel","Blue Whale","","","","","","","","","","","","",""\n'
    '"NK-4","Person","John Example","","","us","","","","","","RU-MFA","RU","","",""\n'
    '"NK-5","Person","Jane Example","","","us","","","","","","RU-MFA;US-OFAC","RU","","",""\n'
)


class FakeNet:
    def __init__(self) -> None:
        base = sanctions.OFAC_BASE
        self.files = {
            base + sanctions.OFAC_SDN_FILE: SDN.encode(),
            base + sanctions.OFAC_ALT_FILE: ALT.encode(),
            base + sanctions.OFAC_ADD_FILE: ADD.encode(),
            sanctions.OPENSANCTIONS_URL: OPENSANCTIONS.encode(),
        }
        self.calls = 0

    def __call__(self, url: str) -> Iterator[bytes]:
        self.calls += 1
        yield self.files[url]


def test_people_and_organisations_kept_with_their_aliases(tmp_path: Path) -> None:
    summary = sanctions.load(tmp_path, now=TUESDAY, fetch=FakeNet())
    names = sanctions.read_names(tmp_path)
    by = {(n.entry_id, n.name): n for n in names}
    assert by[("ofac:11", "DOE, John")].kind == "person"
    assert by[("ofac:11", "DOE, Jon")].name_type == "alias"
    assert by[("ofac:10", "EXAMPLE TRADERS")].kind == "organisation"
    assert by[("ofac:10", "EXAMPLE TRADERS")].programs == "SDGT"
    assert by[("ofac:10", "EXAMPLE TRADERS")].countries == "cuba;us"
    assert by[("ofac:11", "DOE, Jon")].birth_date == "1970;1971"  # not the passport number
    assert not any("SEA" in n.name or "Whale" in n.name for n in names)  # ships left out
    # "IVAN PETROV" repeats the main name in capitals: kept once
    petrov = [n.name for n in names if n.entry_id == "os:NK-1"]
    assert petrov == ["Ivan Petrov", "Иван Петров", "Ivan Petroff"]
    assert by[("os:NK-1", "Иван Петров")].countries == "ru"
    assert summary["entries"] == {
        "ofac/organisation": 1,
        "ofac/person": 1,
        "opensanctions/organisation": 1,
        "opensanctions/person": 2,  # Jane Example; John Example is on a counter-sanctions list only
    }
    assert summary["names_not_in_latin_letters"] == 1
    saved = json.loads((tmp_path / sanctions.CLEAN_DIR / "summary.json").read_text("utf-8"))
    assert len(saved["sources"]) == 4
    assert saved["people_with_a_birth_year"] == {
        "ofac/yes": 1,
        "opensanctions/yes": 1,
        "opensanctions/no": 1,
    }


def test_counter_sanctions_only_entries_are_left_out() -> None:
    assert sanctions.counter_sanctions_only("RU-MFA")
    assert sanctions.counter_sanctions_only("CN-ECL;IR-MFA-SANC")
    assert not sanctions.counter_sanctions_only("RU-MFA;US-OFAC")  # also on another list: kept
    assert not sanctions.counter_sanctions_only("")  # no program given: kept


def test_the_loader_drops_them(tmp_path: Path) -> None:
    path = tmp_path / "os.csv"
    path.write_text(OPENSANCTIONS, encoding="utf-8")
    kept = {n.name for n in sanctions.opensanctions_names(path)}
    assert "Jane Example" in kept
    assert "John Example" not in kept


def test_a_second_run_reuses_the_downloaded_files(tmp_path: Path) -> None:
    net = FakeNet()
    sanctions.load(tmp_path, now=TUESDAY, fetch=net)
    sanctions.load(tmp_path, now=NIGHT, fetch=net)  # cached copies: allowed even at night
    assert net.calls == 4


def test_a_changed_layout_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "os.csv"
    bad.write_text('"id","name"\n"1","x"\n', encoding="utf-8")
    with pytest.raises(sanctions.SourceFormatError, match="missing columns"):
        list(sanctions.opensanctions_names(bad))
    short = tmp_path / "sdn.csv"
    short.write_text('5,"X"\n', encoding="utf-8")
    with pytest.raises(sanctions.SourceFormatError, match="12 columns"):
        list(sanctions.ofac_names(short, short))


def test_the_command_skips_politely_in_a_quiet_window(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sanctions.main(["--data-dir", str(tmp_path)], now=NIGHT, fetch=FakeNet()) == 0
    assert "quiet" in capsys.readouterr().out.lower()
    assert sanctions.main(["--data-dir", str(tmp_path)], now=TUESDAY, fetch=FakeNet()) == 0
    assert "Sanctions lists" in capsys.readouterr().out
