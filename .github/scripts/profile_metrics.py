"""Refresh README graphics from the public GitHub profile."""
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path
import json
import os
import re
from urllib.request import Request, urlopen

USER = "duyguozkan"
OUT = Path("assets/profile")
WIDTH = 840
BLUE = "#49c8ff"
GOLD = "#ffc857"


def fetch(url):
    headers = {"User-Agent": "duyguozkan-profile-metrics"}
    if url.startswith("https://api.github.com/"):
        headers["Accept"] = "application/vnd.github+json"
        if token := os.getenv("GH_TOKEN"):
            headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return response.read().decode()


def calendar(page):
    cells = re.findall(r'data-date="([^"]+)"[^>]+id="(contribution-day[^"]+)"', page)
    counts = re.findall(r'<tool-tip[^>]+for="(contribution-day[^"]+)"[^>]*>\s*(No|[\d,]+) contribution', page, re.I)
    by_id = {key: 0 if value.lower() == "no" else int(value.replace(",", "")) for key, value in counts}
    days = sorted((date.fromisoformat(day), by_id[key]) for day, key in cells if key in by_id)
    if len(days) < 350 or len(cells) != len(days):
        raise ValueError("GitHub katkı takvimi eksik")
    if any(b - a != timedelta(days=1) for (a, _), (b, _) in zip(days, days[1:])):
        raise ValueError("GitHub katkı takvimindeki tarihler ardışık değil")
    return days


def label(x, y, value, size=16, color="#e6f2ff"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}">{escape(str(value))}</text>'


def frame(name, width, height):
    return (f'<rect x=".5" y=".5" width="{width-1}" height="{height-1}" '
            'rx="9" fill="#111923" stroke="#334154"/>')


def svg_markup(name, title, width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">'
            f'<title>{escape(title)}</title>{frame(name, width, height)}'
            '<g font-family="system-ui,sans-serif">'
            + label(20, 28, title, 17) + body + '</g></svg>')


def svg(name, title, width, height, body):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.svg").write_text(svg_markup(name, title, width, height, body) + "\n", encoding="utf-8")


def contributions(days):
    longest = run = 0
    for _, count in days:
        run = run + 1 if count else 0
        longest = max(longest, run)
    end = len(days) if days[-1][1] else len(days) - 1
    current = 0
    for _, count in reversed(days[:end]):
        if not count:
            break
        current += 1
    return sum(count for _, count in days), current, longest


def panel(name, title, values, width=410, height=124):
    body = ""
    step = (width - 40) / len(values)
    for index, (value, caption) in enumerate(values):
        x = round(20 + step * index)
        color = [BLUE, "#43f2da", GOLD][index]
        body += label(x, 70, value, 24, color) + label(x, 91, caption, 13, "#bed3ee")
    svg(name, title, width, height, body)


def dashboard(days, total, current, longest, repos, stars, language_summary):
    grid = []
    first = days[0][0]
    for day, count in days:
        week, weekday = divmod((day - first).days + (first.weekday() + 1) % 7, 7)
        color = GOLD if count >= 5 else "#50d9ba" if count >= 2 else BLUE if count else "#2a394a"
        grid.append(f'<rect x="{20 + week * 7.8:.1f}" y="{77 + weekday * 7}" width="5.8" height="5" '
                    f'rx="1" fill="{color}"><title>{day.isoformat()} · {count} katkı</title></rect>')

    recent = days[-30:]
    maximum = max(1, *(count for _, count in recent))
    points = [(459 + index * 12.4, 121 - count * 44 / maximum)
              for index, (_, count) in enumerate(recent)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    markers = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{GOLD if count == maximum else BLUE}">'
        f'<title>{day.isoformat()} · {count} katkı</title></circle>'
        for (x, y), (day, count) in zip(points, recent) if count
    )

    metrics = [
        f"{total} yıllık katkı", f"{repos} açık depo", f"{stars} yıldız",
        f"{current} gün güncel seri", f"{longest} gün en uzun seri",
    ]
    body = "".join(label(x, 29, value, 15) for x, value in zip((20, 175, 315, 437, 627), metrics))
    body += (
        '<path d="M20 43H820M20 133H820" stroke="#334154"/>'
        + label(20, 63, "Katkı takvimi · Son 1 yıl", 13, "#bed3ee")
        + label(459, 63, "Günlük aktivite · Son 30 gün", 13, "#bed3ee")
        + "".join(grid)
        + '<path d="M459 121H820" stroke="#334154"/>'
        + f'<polyline points="{line}" fill="none" stroke="{BLUE}" stroke-width="1.65" stroke-linejoin="round"/>'
        + markers
        + label(20, 153, "Diller · " + language_summary, 12, "#bed3ee")
    )
    artwork = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="167" viewBox="0 0 840 167" role="img">'
        '<title>GitHub katkı ve istatistik özeti</title>'
        '<rect width="840" height="167" rx="6" fill="#111923"/>'
        '<g font-family="system-ui,sans-serif">' + body + '</g></svg>\n'
    )
    (OUT / "dashboard.svg").write_text(artwork, encoding="utf-8")


def languages(repos):
    totals = Counter()
    for repo in repos:
        if repo["fork"] or repo["private"] or not repo["language"]:
            continue
        totals.update(json.loads(fetch(repo["languages_url"])))
    total = sum(totals.values())
    if not total:
        svg("languages", "Dil dağılımı", 410, 124,
            label(20, 64, "Henüz ölçülebilir dil verisi yok.", 16, "#bed3ee")
            + label(20, 87, "Kaynak: herkese açık, fork olmayan depolar", 14, "#bed3ee"))
        return "Henüz ölçülebilir veri yok"
    colors = [BLUE, "#43f2da", GOLD, "#5985e6", "#adbcf8", "#8195af"]
    top = totals.most_common(5)
    if remainder := total - sum(count for _, count in top):
        top.append(("Diğer", remainder))
    x = 20
    body = ""
    for index, (language, count) in enumerate(top):
        share = count / total
        length = 370 * share
        body += (f'<rect x="{x:.2f}" y="44" width="{length:.2f}" height="6" fill="{colors[index]}"/>'
                 + label(20 + (index % 2) * 185, 72 + (index // 2) * 18,
                         f"{language} · %{share * 100:.1f}", 14, colors[index]))
        x += length
    svg("languages", "Dil dağılımı · Açık depolar", 410, 124, body)
    return " / ".join(f"{name[:20]} %{100 * count / total:.0f}" for name, count in top[:2])


def main():
    root = f"https://api.github.com/users/{USER}"
    days = calendar(fetch(f"https://github.com/users/{USER}/contributions"))
    repos = []
    for page in range(1, 100):
        batch = json.loads(fetch(f"{root}/repos?per_page=100&page={page}"))
        repos.extend(batch)
        if len(batch) < 100:
            break
    contributions_total, current, longest = contributions(days)
    stars = sum(repo["stargazers_count"] for repo in repos)
    panel("stats", "GitHub istatistikleri", [
        (contributions_total, "Yıllık katkı"), (len(repos), "Açık depo"), (stars, "Yıldız")])
    panel("streak", "Katkı serisi · Son 1 yıl", [
        (f"{current} gün", "Güncel seri"), (f"{longest} gün", "En uzun seri")])
    language_summary = languages(repos)
    dashboard(days, contributions_total, current, longest, len(repos), stars, language_summary)


if __name__ == "__main__":
    main()
