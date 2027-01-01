import asyncio
import json
import os
from pathlib import Path

from jobs.ota_rates import OTAJobResult, run_ota_rates


def partner_summary(result: OTAJobResult) -> str:
    """Only expose aggregate counts and fixed labels, never raw provider errors."""
    lines = [
        "### Booking.com 合作來源",
        f"設定對應 {len(result.mapped_hotels)} 家，實查 {len(result.attempts)} 家，"
        f"查詢 {sum(result.attempts.values())} 次，符合條件 {sum(result.matched_rows.values())} 筆，"
        f"實際寫入 {result.observations} 筆。",
    ]
    labels = {
        "demo": "示範模式", "disabled": "來源未啟用",
        "credentials_missing": "缺少合作憑證", "no_mappings": "未設定飯店對應",
    }
    if result.skip_reasons:
        lines.append("整批略過原因為" + "、".join(labels[key] for key in result.skip_reasons) + "。")
    if result.provider_stop_http:
        lines.append(f"來源因 HTTP {result.provider_stop_http} 停止，後續飯店未查詢。")
    if "demo" in result.skip_reasons:
        return "\n".join(lines)
    lines.extend(["", "|優先飯店|查詢次數|符合筆數|狀態|", "|---|---:|---:|---|"])
    names = json.loads(Path("public/data/hotel_names_zh.json").read_bytes())["names"]
    for key in ("intercontinental_taipei", "w_taipei"):
        name = names[key]
        calls = result.attempts.get(key, 0)
        rows = result.matched_rows.get(key, 0)
        errors = [f["error"] for f in result.failures if f["hotel_id"] == key]
        if key not in result.mapped_hotels:
            status = "未設定對應"
        elif result.skip_reasons:
            status = "整批略過"
        elif rows:
            status = "部分取得" if errors else "已取得"
        elif any(e.startswith("Cooldown active") for e in errors):
            status = "冷卻中"
        elif calls:
            status = "查無報價" if errors == ["No OTA rates returned"] * calls else "查詢或驗證失敗"
        elif errors:
            status = "設定異常"
        elif result.provider_stop_http:
            status = "來源提前停止"
        else:
            status = "未查詢"
        lines.append(f"|{name}|{calls}|{rows}|{status}|")
    return "\n".join(lines)


if __name__ == "__main__":
    result = asyncio.run(run_ota_rates())
    print(result.model_dump_json(indent=2))
    if path := os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(path).open("a", encoding="utf-8") as handle:
            print(partner_summary(result), file=handle)
