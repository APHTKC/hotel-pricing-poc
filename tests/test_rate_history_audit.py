import json

import pytest

from scripts import deduplicate_rate_history as audit


def test_daily_audit_keeps_same_day_price_changes_and_exact_duplicates(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(audit, "SOURCE", tmp_path)
    month = tmp_path / "2027-01"
    month.mkdir()
    shard = month / "2027-01-01.jsonl"
    rows = [
        dict(hotel_id="example", source_platform="official", room_type_code="king",
             rate_plan_code="flex", check_in="2027-01-20", check_out="2027-01-21",
             queried_at=f"2027-01-01T{hour}:00:00Z", total_price=price)
        for hour, price in [(10, 8000), (11, 8300), (11, 8300)]
    ]
    original = b"\r\n".join(json.dumps(row).encode() for row in rows)
    shard.write_bytes(original)
    audit.main()
    assert shard.read_bytes() == original
    assert list(month.iterdir()) == [shard]
    output = capsys.readouterr().out
    assert shard.name in output
    assert "3 observations, 2 within-shard repeats" in output


def test_invalid_history_identifies_line_without_rewriting(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "SOURCE", tmp_path)
    shard = tmp_path / "2027-01.jsonl"
    original = b"{}\n{"
    shard.write_bytes(original)
    with pytest.raises(ValueError, match="2027-01.jsonl line 2"):
        audit.main()
    assert shard.read_bytes() == original
