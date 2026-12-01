"""Render the fixed operating-criteria examples from archived daily candles."""

import json
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = {
    "ag": ("candidate-monitor", "381620", "2026-11-20", (10, 20)),
    "ak": ("candidate-monitor", "372320", "2026-11-25", (10, 20, 40)),
    "ah": ("ah-monitor", "092040", "2026-12-01", (4, 60)),
    "first-rise": ("first-rise-monitor", "211270", "2026-10-23", (3, 10, 20)),
}


def render(rows, day, periods, target):
    daily = {row["d"]: row for row in rows if row["d"] <= day and row.get("complete") is not False}
    bars = [daily[d] for d in sorted(daily)]
    assert bars[-1]["d"] == day and len(bars) >= 32 + max(periods)
    closes = [bar["c"] for bar in bars]
    start = len(bars) - 32
    averages = [[sum(closes[i-p+1:i+1])/p for i in range(start, len(bars))] for p in periods]
    bars = bars[start:]
    low = min(min(b["l"] for b in bars), *(min(a) for a in averages))
    high = max(max(b["h"] for b in bars), *(max(a) for a in averages))
    vmax = max(b["v"] for b in bars) or 1
    img = Image.new("RGB", (760, 332), "#ffffff")
    draw = ImageDraw.Draw(img)
    left, right, top, bottom = 76, 738, 36, 231
    step = (right-left)/len(bars)
    x = lambda i: left + step*(i+.5)
    y = lambda price: bottom - (price-low)/(high-low or 1)*(bottom-top)
    draw.rectangle((right-step, top-5, right, 304), fill="#fff1cc")
    for j in range(5):
        value = low + (high-low)*j/4
        draw.line((left, y(value), right, y(value)), fill="#e2e8e5")
        draw.text((9, y(value)-8), f"{value:,.0f}", fill="#43534d", font_size=15)
    for i, bar in enumerate(bars):
        pos = x(i)
        color = "#bc283a" if bar["c"] >= bar["o"] else "#2562ad"
        draw.line((pos, y(bar["h"]), pos, y(bar["l"])), fill=color, width=2)
        upper, lower = sorted((y(bar["o"]), y(bar["c"])))
        draw.rectangle((pos-4, upper, pos+4, max(upper+1, lower)), fill=color)
        draw.rectangle((pos-4, 300-49*bar["v"]/vmax, pos+4, 300), fill=color)
    for i, (p, values, color) in enumerate(zip(periods, averages, ("#00704e", "#a35606", "#783589"))):
        draw.line([(x(j), y(value)) for j, value in enumerate(values)], fill=color, width=3)
        draw.text((left+i*86, 8), f"MA{p}", fill=color, font_size=17)
    draw.text((9, 252), "VOL", fill="#43534d", font_size=15)
    for i in (0, 10, 20):
        draw.text((x(i), 307), bars[i]["d"][5:], fill="#43534d", font_size=15)
    draw.text((right-51, 307), day[5:], fill="#6e4900", font_size=16)
    img.save(target)


if __name__ == "__main__":
    for key, (source, code, day, periods) in EXAMPLES.items():
        payload = json.loads((ROOT / "data" / f"{source}.json").read_text(encoding="utf-8"))
        row = next(r for field in ("candidates", "history", "analysisHistory") for r in payload.get(field, [])
                   if r["code"] == code and r["dailySignalDate"] == day)
        chart = row["displayCharts"]["daily"]
        target = ROOT / "data" / f"admission-example-{key}.png"
        render(chart.get("history", []) + chart.get("series", []), day, periods, target)
