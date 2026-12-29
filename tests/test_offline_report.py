from pathlib import Path
import re

from olyder.report import save_report


def luminance(color):
    srgb = [int(color[index:index + 2], 16) / 255 for index in (0, 2, 4)]
    channels = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in srgb]
    return sum(weight * value for weight, value in zip((0.2126, 0.7152, 0.0722), channels))


def test_offline_report_and_contrast(tmp_path):
    files = save_report({"status": "blocked", "checks": [
        {"id": "example", "type": "command", "status": "blocked", "duration_ms": 1,
         "exit_code": None, "details": "Missing command"}
    ]}, tmp_path)
    html = Path(files["html"]).read_text(encoding="utf-8")
    assert not re.search(r"<(?:script|link|img|iframe)\b|url\(", html, re.I)
    assert "Missing command" in html
    assert 'tabindex="0"' in html
    palettes = re.findall(r":root\s*\{([^}]+)\}", html)
    assert len(palettes) == 2
    for palette in palettes:
        colors = dict(re.findall(r"--([\w-]+):\s*#([0-9a-f]{6})\b", palette))
        for name in ("text", "muted", "pass", "fail", "blocked"):
            high, low = sorted((luminance(colors[name]), luminance(colors["page"])), reverse=True)
            assert (high + 0.05) / (low + 0.05) >= 4.5, name
