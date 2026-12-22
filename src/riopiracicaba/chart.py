"""A small SVG picture of the forecast, in Portuguese, for the README and for sharing."""

from __future__ import annotations

from html import escape

import pandas as pd

from riopiracicaba.live import Record
from riopiracicaba.stations import FLOOD_LEVEL

WIDTH, HEIGHT = 860, 470
LEFT, RIGHT, TOP, BOTTOM = 56, 28, 128, 78
DAYS = 3
STYLE = """
.bg{fill:#ffffff}.ink{fill:#191919}.sec{fill:#666666}.grid{stroke:#e7e7e7}.axis{stroke:#c2c2c2}
.limit{stroke:#666666;stroke-width:1.5;stroke-dasharray:6 4}
.river{stroke:#257de0;fill:none;stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round}
.next{stroke:#f47230;fill:none;stroke-width:2.5}.dot{fill:#f47230;stroke:#ffffff;stroke-width:2}
.range{fill:#f47230;opacity:.13}
text{font-family:'Segoe UI',Helvetica,Arial,sans-serif;font-size:14px}
.title{font-size:22px;font-weight:700}
@media (prefers-color-scheme:dark){.bg{fill:#191919}.ink{fill:#efefef}.sec{fill:#9c9c9c}
.grid{stroke:#303030}.axis{stroke:#474747}.limit{stroke:#9c9c9c}.river{stroke:#338ced}
.next{stroke:#e76624}.dot{fill:#e76624;stroke:#191919}.range{fill:#e76624;opacity:.2}}
"""


def metres(value: float) -> str:
    return f"{value:.2f}".replace(".", ",") + " m"


def picture(level: pd.Series, record: Record, kind: str = "day_old") -> str:
    """The last days of the river, the forecast for 6 and 12 hours, and the height it should stay under."""
    hour = pd.Timestamp(record["hour"])
    said = record[kind]
    past = level[hour - pd.Timedelta(days=DAYS) : hour].dropna()
    start, end = hour - pd.Timedelta(days=DAYS), hour + pd.Timedelta(hours=15)
    top = max(FLOOD_LEVEL + 0.5, float(past.max()) + 0.4, said["high12"] + 0.4)
    bottom = min(float(past.min()), said["6"], said["12"]) - 0.4

    def x(moment: pd.Timestamp) -> float:
        return round(LEFT + float((moment - start) / (end - start)) * (WIDTH - LEFT - RIGHT), 1)

    def y(value: float) -> float:
        return round(TOP + (top - value) / (top - bottom) * (HEIGHT - TOP - BOTTOM), 1)

    def text(px: float, py: float, words: str, style: str = "sec", anchor: str = "start") -> str:
        return f'<text x="{px}" y="{py}" class="{style}" text-anchor="{anchor}">{escape(words)}</text>'

    ahead = [(hour + pd.Timedelta(hours=h), said[str(h)]) for h in (6, 12)]
    limit = y(FLOOD_LEVEL)
    floor = HEIGHT - BOTTOM
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        f'aria-label="{escape(summary(record, kind))}"><style>{STYLE}</style>',
        f'<rect class="bg" width="{WIDTH}" height="{HEIGHT}" rx="10"/>',
        text(24, 38, f"Rio Piracicaba: {metres(record['level'])}", "ink title"),
        text(24, 62, f"Leitura de {hour:%d/%m, %H}h. {warning_words(said)}"),
        '<line class="river" x1="24" x2="46" y1="90" y2="90"/>',
        text(54, 95, "Rio medido", "ink"),
        '<line class="next" x1="150" x2="172" y1="90" y2="90"/>',
        text(180, 95, "Previsão", "ink"),
        '<rect class="range" x="262" y="82" width="22" height="16"/>',
        text(292, 95, "Pode chegar até aqui", "ink"),
    ]
    for value in range(int(bottom) + 1, int(top) + 1):
        parts.append(f'<line class="grid" x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{y(value)}" y2="{y(value)}"/>')
        parts.append(text(LEFT - 8, y(value) + 5, f"{value} m", anchor="end"))
    for day in pd.date_range(start.ceil("D"), end, freq="D"):
        parts.append(text(x(day), HEIGHT - BOTTOM + 22, f"{day:%d/%m}", anchor="middle"))
    line = " ".join(f"{x(t)},{y(v)}" for t, v in past.items())
    corner = f"{x(hour)},{y(record['level'])}"
    path = " ".join([corner, *(f"{x(t)},{y(v)}" for t, v in ahead)])
    far = x(ahead[-1][0])
    parts += [
        f'<line class="axis" x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{floor}" y2="{floor}"/>',
        f'<line class="limit" x1="{LEFT}" x2="{WIDTH - RIGHT}" y1="{limit}" y2="{limit}"/>',
        text(LEFT + 6, limit - 7, f"Transborda, segundo a imprensa: {metres(FLOOD_LEVEL)}"),
        f'<polygon class="range" points="{corner} {far},{y(said["high12"])} {far},{y(said["12"])}"/>',
        f'<polyline class="river" points="{line}"/><polyline class="next" points="{path}"/>',
        *(f'<circle class="dot" cx="{x(t)}" cy="{y(v)}" r="5"/>' for t, v in ahead),
        text(24, HEIGHT - 28, "Experimento, não é alerta oficial. Em emergência, siga a Defesa Civil: 199."),
        text(24, HEIGHT - 10, "Dados: ANA e SP Águas (nível e chuva) e Open-Meteo (previsão de chuva)."),
        "</svg>",
    ]
    return "\n".join(parts) + "\n"


def warning_words(said: Record) -> str:
    six, twelve = metres(said["6"]), metres(said["12"])
    start = f"Previsto: {six} em 6 h e {twelve} em 12 h."
    return f"{start} Pode passar do nível de transbordamento." if said["warning"] else start


def summary(record: Record, kind: str = "day_old") -> str:
    """The forecast in one Portuguese sentence, for people who do not see the picture."""
    hour = pd.Timestamp(record["hour"])
    return f"Rio Piracicaba a {metres(record['level'])} em {hour:%d/%m às %H}h. {warning_words(record[kind])}"
