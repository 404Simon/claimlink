"""Tests for the ``claimlink usage`` command."""

import json
from pathlib import Path

import pytest

from claimlink import storage
from claimlink.cli import main
from claimlink.errors import ClaimUsageError
from claimlink.usage import collect, parse

HEADER_PREFIX = "#claimlink-lock:"

LOCK = {
    "schema_version": 1,
    "claims": {
        "number of papers": {"name": "number of papers", "value": 42},
        "model accuracy": {"name": "model accuracy", "value": 0.9},
    },
    "artifacts": {
        "result figure": {
            "name": "result figure",
            "path": "figure.pdf",
            "file": {"sha256": "", "size": 0},
        }
    },
}


def write_lock(path: Path) -> str:
    path.write_text(json.dumps(LOCK), encoding="utf-8")
    return storage.fingerprint(storage.load(path))


def write_clmdata(path: Path, lock_hash: str, *rows: str) -> None:
    body = "".join(row + "\n" for row in rows)
    path.write_text(HEADER_PREFIX + lock_hash + "\n" + body, encoding="utf-8")


def test_parse_returns_header_and_rows(tmp_path):
    data = tmp_path / "main.clmdata"
    write_clmdata(
        data, "a" * 64, "number-of-papers,value,1,2,3", "model-accuracy,value,2,2,4"
    )

    lock_hash, rows = parse(data)

    assert lock_hash == "a" * 64
    assert rows == [
        {
            "key": "number-of-papers",
            "kind": "value",
            "occurrence": 1,
            "section": "2",
            "page": "3",
            "line": 2,
        },
        {
            "key": "model-accuracy",
            "kind": "value",
            "occurrence": 2,
            "section": "2",
            "page": "4",
            "line": 3,
        },
    ]


def test_parse_handles_crlf(tmp_path):
    data = tmp_path / "main.clmdata"
    data.write_bytes(
        (HEADER_PREFIX + "a" * 64 + "\r\nnumber-of-papers,value,1,0,1\r\n").encode()
    )

    assert parse(data) == (
        "a" * 64,
        [
            {
                "key": "number-of-papers",
                "kind": "value",
                "occurrence": 1,
                "section": "0",
                "page": "1",
                "line": 2,
            }
        ],
    )


def test_parse_header_only_file(tmp_path):
    data = tmp_path / "main.clmdata"
    write_clmdata(data, "a" * 64)

    assert parse(data) == ("a" * 64, [])


def test_parse_rejects_malformed_row(tmp_path):
    data = tmp_path / "main.clmdata"
    write_clmdata(data, "a" * 64, "number-of-papers,value,1,0")

    with pytest.raises(ClaimUsageError) as excinfo:
        parse(data)

    assert str(excinfo.value).startswith(f"{data}:2:")
    assert "5" in str(excinfo.value)


@pytest.mark.parametrize("occurrence", ["x", "0"])
def test_parse_rejects_non_positive_occurrence(tmp_path, occurrence):
    data = tmp_path / "main.clmdata"
    write_clmdata(data, "a" * 64, f"number-of-papers,value,{occurrence},0,1")

    with pytest.raises(ClaimUsageError) as excinfo:
        parse(data)

    assert str(excinfo.value).startswith(f"{data}:2:")
    assert "positive integer" in str(excinfo.value)


def test_parse_rejects_missing_header(tmp_path):
    data = tmp_path / "main.clmdata"
    data.write_text("number-of-papers,value,1,0,1\n", encoding="utf-8")

    with pytest.raises(ClaimUsageError) as excinfo:
        parse(data)

    assert str(excinfo.value).startswith(f"{data}:1:")


@pytest.mark.parametrize(
    "header",
    [
        HEADER_PREFIX + "a" * 63,
        HEADER_PREFIX + "a" * 65,
        HEADER_PREFIX + "A" * 64,
        "",
    ],
    ids=["63-hex", "65-hex", "uppercase", "empty"],
)
def test_parse_rejects_malformed_header(tmp_path, header):
    data = tmp_path / "main.clmdata"
    data.write_text(header + "\nnumber-of-papers,value,1,0,1\n", encoding="utf-8")

    with pytest.raises(ClaimUsageError) as excinfo:
        parse(data)

    assert str(excinfo.value).startswith(f"{data}:1:")
    assert "64 lowercase hex" in str(excinfo.value)


def test_collect_rejects_lock_mismatch(tmp_path):
    lock = tmp_path / "claim-lock.json"
    write_lock(lock)
    data = tmp_path / "main.clmdata"
    write_clmdata(data, "b" * 64, "number-of-papers,value,1,0,1")

    with pytest.raises(ClaimUsageError) as excinfo:
        collect(data, lock)

    message = str(excinfo.value)
    assert "b" * 12 in message
    assert storage.fingerprint(storage.load(lock))[:12] in message
    assert "claimlink export" in message


def test_collect_rejects_missing_lock(tmp_path):
    data = tmp_path / "main.clmdata"
    write_clmdata(data, "a" * 64, "number-of-papers,value,1,0,1")

    with pytest.raises(ClaimUsageError, match="lock file not found"):
        collect(data, tmp_path / "claim-lock.json")


def test_collect_rejects_unknown_key(tmp_path):
    lock = tmp_path / "claim-lock.json"
    lock_hash = write_lock(lock)
    data = tmp_path / "main.clmdata"
    write_clmdata(data, lock_hash, "gone-key,value,1,0,1")

    with pytest.raises(ClaimUsageError) as excinfo:
        collect(data, lock)

    message = str(excinfo.value)
    assert message.startswith(f"{data}:2:")
    assert "unknown claim key 'gone-key'" in message


def test_collect_rejects_claim_without_a_name(tmp_path):
    lock = tmp_path / "claim-lock.json"
    lock.write_text('{"claims": {"n": {"value": 1}}}', encoding="utf-8")
    lock_hash = storage.fingerprint(storage.load(lock))
    data = tmp_path / "main.clmdata"
    write_clmdata(data, lock_hash, "n,value,1,0,1")

    with pytest.raises(ClaimUsageError) as excinfo:
        collect(data, lock)

    message = str(excinfo.value)
    assert message.startswith(f"{lock}:")
    assert "claim 'n' has no valid name" in message


def test_collect_resolves_claim_and_artifact_names(tmp_path):
    lock = tmp_path / "claim-lock.json"
    lock_hash = write_lock(lock)
    data = tmp_path / "main.clmdata"
    write_clmdata(
        data,
        lock_hash,
        "model-accuracy,value,1,2,3",
        "result-figure,figure,2,2,3",
    )

    assert collect(data, lock) == {
        "schema_version": 1,
        "lock_hash": lock_hash,
        "document": "main",
        "uses": [
            {
                "claim": "model accuracy",
                "key": "model-accuracy",
                "kind": "value",
                "occurrence": 1,
                "section": "2",
                "page": "3",
            },
            {
                "claim": "result figure",
                "key": "result-figure",
                "kind": "figure",
                "occurrence": 2,
                "section": "2",
                "page": "3",
            },
        ],
    }


def test_usage_cli_reports_a_nameless_claim_cleanly(tmp_path, capsys):
    lock = tmp_path / "claim-lock.json"
    lock.write_text('{"claims": {"n": {"value": 1}}}', encoding="utf-8")
    lock_hash = storage.fingerprint(storage.load(lock))
    write_clmdata(tmp_path / "main.clmdata", lock_hash, "n,value,1,0,1")

    assert (
        main(
            [
                "usage",
                "--input",
                str(tmp_path / "main.clmdata"),
                "--lock",
                str(lock),
            ]
        )
        == 1
    )

    captured = capsys.readouterr()
    assert captured.err.startswith("claimlink: error:")
    assert "claim 'n' has no valid name" in captured.err


def test_usage_cli_writes_default_output(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    lock_hash = write_lock(tmp_path / "claim-lock.json")
    write_clmdata(tmp_path / "main.clmdata", lock_hash, "number-of-papers,value,1,0,1")

    assert main(["usage", "--input", "main.clmdata"]) == 0

    out = capsys.readouterr().out
    assert out == f"Wrote {Path('main.json')}\n"
    payload = json.loads((tmp_path / "main.json").read_text(encoding="utf-8"))
    assert payload["document"] == "main"
    assert payload["lock_hash"] == lock_hash
    assert payload["uses"] == [
        {
            "claim": "number of papers",
            "key": "number-of-papers",
            "kind": "value",
            "occurrence": 1,
            "section": "0",
            "page": "1",
        }
    ]
