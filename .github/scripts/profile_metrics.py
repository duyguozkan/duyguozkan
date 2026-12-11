"""Refresh README graphics from the public GitHub profile."""
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path
import json
import math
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


def recent_activity_frame(name, width, height):
    return f"""
    <defs>
      <linearGradient id="{name}-bg" x2="0.92" y2="1">
        <stop stop-color="#162e55"/><stop offset=".48" stop-color="#09182e"/><stop offset="1" stop-color="#10233e"/>
      </linearGradient>
      <linearGradient id="{name}-edge" x2="1" y2=".8">
        <stop stop-color="#39b7ff"/><stop offset=".6" stop-color="#28456b"/><stop offset="1" stop-color="#4ff4da"/>
      </linearGradient>
    </defs>
    <rect x="1" y="1" width="{width-2}" height="{height-2}" rx="24" fill="url(#{name}-bg)" stroke="url(#{name}-edge)" stroke-width="2"/>
    <path d="M24 2h90" stroke="#4ff4da" stroke-width="2" stroke-linecap="round"/>"""


def frame(name, width, height):
    if name == "recent-activity":
        return recent_activity_frame(name, width, height)
    return (f'<rect x=".5" y=".5" width="{width-1}" height="{height-1}" '
            'rx="9" fill="#111923" stroke="#334154"/>')


def svg_markup(name, title, width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">'
            f'<title>{escape(title)}</title>{frame(name, width, height)}'
            '<g font-family="system-ui,sans-serif">'
            + (label(28, 43, title, 23) if name == "recent-activity"
               else label(20, 28, title, 17)) + body + '</g></svg>')


def svg(name, title, width, height, body):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.svg").write_text(svg_markup(name, title, width, height, body) + "\n", encoding="utf-8")


def contributions(days):
    start = days[0][0] - timedelta(days=(days[0][0].weekday() + 1) % 7)
    blocks = []
    for day, count in days:
        week, weekday = divmod((day - start).days, 7)
        x = 80 + week * 13.6 - weekday * 7.5
        y = 103 + week * .55 + weekday * 10
        height = min(67, round(y - 58), round(15 * math.log2(count + 1)))
        top = y - height
        color = GOLD if count >= 5 else "#43f2da" if count >= 2 else BLUE if count else "#263448"
        sides = ""
        if height:
            sides = (f'<path fill="#1362b0" d="M{x},{top+8}l6,-3v{height}l-6,3z"/>'
                     f'<path fill="#225486" d="M{x},{top+8}l-6,-3v{height}l6,3z"/>'
                     f'<path fill="none" stroke="{color}" opacity=".65" d="M{x},{top+8}v{height}"/>')
        glow = f' class="peak" filter="url(#peak)"' if count else ""
        blocks.append(f'<g><title>{day.isoformat()} · {count} katkı</title>{sides}'
                      f'<path{glow} fill="{color}" d="M{x},{top+2}l6,3 -6,3 -6,-3z"/></g>')
    interval = f"{days[0][0]:%d.%m.%Y} – {days[-1][0]:%d.%m.%Y}"
    legend = "".join(
        f'<circle cx="{440 + i * 94}" cy="219" r="3" fill="{color}"/>'
        + label(453 + i * 94, 223, caption, 13, "#bed3ee")
        for i, (caption, color) in enumerate([("0", "#405a7c"), ("1", BLUE), ("2–4", "#43f2da"), ("5+", GOLD)])
    )
    svg("contributions-3d", "3D katkı takvimi", WIDTH, 242,
        '<style>.peak{animation:glow 4s ease-in-out infinite}@keyframes glow{50%{opacity:.62}}'
        '@media(prefers-reduced-motion:reduce){.peak{animation:none}}</style>'
        '<defs><filter id="peak" x="-100%" y="-150%" width="300%" height="400%">'
        '<feGaussianBlur stdDeviation="2" result="glow"/><feMerge><feMergeNode in="glow"/>'
        '<feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
        + label(20, 49, interval, 12, "#aac6e6")
        + "".join(blocks) + label(20, 223, "Günlük katkı", 12, "#bed3ee") + legend)

    recent = days[-30:]
    maximum = max(1, *(count for _, count in recent))
    axis_step = max(1, math.ceil(maximum / 4))
    ticks = list(range(0, maximum + axis_step, axis_step))
    scale_max = ticks[-1]
    base = 153
    points = [(54 + i * 25.65, base - count / scale_max * 101) for i, (_, count) in enumerate(recent)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    grid = "".join(
        f'<path d="M54,{base-value/scale_max*101:.1f}H808" stroke="#283649" stroke-dasharray="2 5"/>'
        + label(29, base - value / scale_max * 101 + 4, value, 12, "#9fb9d9")
        for value in ticks
    )
    markers = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{GOLD if count == maximum else "#43f2da"}">'
        f'<title>{day.isoformat()} · {count} katkı</title></circle>'
        for (x, y), (day, count) in zip(points, recent) if count
    )
    dates = "".join(label(points[i][0] - 12, 176, recent[i][0].strftime("%d.%m"), 12, "#bed3ee")
                    for i in [0, 7, 14, 21, 29])
    svg("activity", "Günlük aktivite · Son 30 gün", WIDTH, 192,
        '<defs><linearGradient id="line-color"><stop stop-color="#3ab4ff"/><stop offset=".6" stop-color="#43f2da"/>'
        '<stop offset="1" stop-color="#ffc857"/></linearGradient>'
        '<linearGradient id="area" x2="0" y2="1"><stop stop-color="#43f2da" stop-opacity=".30"/>'
        '<stop offset="1" stop-color="#43f2da" stop-opacity="0"/></linearGradient></defs>'
        + grid + f'<polygon points="{points[0][0]},{base} {line} {points[-1][0]},{base}" fill="url(#area)"/>'
        + f'<polyline points="{line}" fill="none" stroke="url(#line-color)" stroke-width="2" stroke-linejoin="round"/>'
        + markers + dates)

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
    if name == "trophy":
        for index, (value, caption) in enumerate(values):
            x, y = 20 + 190 * (index % 2), 55 + 39 * (index // 2)
            body += label(x, y, value, 16, GOLD) + label(x, y + 17, caption, 13, "#bed3ee")
    else:
        step = (width - 40) / len(values)
        for index, (value, caption) in enumerate(values):
            x = round(20 + step * index)
            color = [BLUE, "#43f2da", GOLD][index]
            body += label(x, 70, value, 24, color) + label(x, 91, caption, 13, "#bed3ee")
    svg(name, title, width, height, body)


def dashboard():
    names = ("stats", "streak", "trophy", "languages")
    cards = []
    for index, name in enumerate(names):
        document = (OUT / f"{name}.svg").read_text(encoding="utf-8").strip()
        x, y = (index % 2) * 430, (index // 2) * 138
        cards.append(f'<g transform="translate({x},{y})">{document}</g>')
    (OUT / "dashboard.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="262" viewBox="0 0 840 262" role="img">'
        '<title>GitHub istatistikleri, katkı serisi, Trophy ve dil dağılımı</title>'
        + "".join(cards) + '</svg>\n', encoding="utf-8"
    )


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
        return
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


def recent_activity(events):
    entries = []
    seen = set()
    names = {"PushEvent": "Kod güncellendi", "PullRequestEvent": "Pull request",
             "IssuesEvent": "Issue", "CreateEvent": "Dal veya depo oluşturuldu",
             "ReleaseEvent": "Sürüm", "WatchEvent": "Yıldız verildi",
             "ForkEvent": "Depo çatallandı", "IssueCommentEvent": "Yorum",
             "PullRequestReviewEvent": "Kod incelemesi", "DeleteEvent": "Dal veya etiket silindi"}
    for event in events:
        repo = event["repo"]["name"]
        action = names.get(event["type"])
        day = event["created_at"][:10]
        key = (day, repo, action)
        if not action or key in seen:
            continue
        seen.add(key)
        entries.append(key)
        if len(entries) == 5:
            break
    if not entries:
        svg("recent-activity", "Son GitHub aktiviteleri", WIDTH, 125,
            label(28, 86, "Yakın tarihli herkese açık etkinlik bulunamadı.", 16, "#bed3ee"))
        return
    body = f'<path d="M46 94V{94 + (len(entries)-1)*64}" stroke="#3683aa" stroke-width="2"/>'
    for index, (day, repo, action) in enumerate(entries):
        position = 94 + index * 64
        color = "#43f2da" if index == 0 else BLUE
        body += (f'<circle cx="46" cy="{position}" r="8" fill="#10233e" stroke="{color}" stroke-width="2"/>'
                 f'<circle cx="46" cy="{position}" r="3" fill="{color}"/>'
                 f'<rect x="70" y="{position-22}" width="735" height="52" rx="13" fill="#102a47" stroke="#264c72"/>'
                 + label(89, position, action, 16)
                 + label(89, position + 20, repo[:69], 13, "#aac6e6")
                 + label(700, position + 5, date.fromisoformat(day).strftime("%d.%m.%Y"), 13, color))
    svg("recent-activity", "Son GitHub aktiviteleri", WIDTH, 146 + (len(entries)-1)*64, body)


def main():
    root = f"https://api.github.com/users/{USER}"
    days = calendar(fetch(f"https://github.com/users/{USER}/contributions"))
    repos = []
    for page in range(1, 100):
        batch = json.loads(fetch(f"{root}/repos?per_page=100&page={page}"))
        repos.extend(batch)
        if len(batch) < 100:
            break
    events = json.loads(fetch(f"{root}/events/public?per_page=30"))
    contributions_total, current, longest = contributions(days)
    stars = sum(repo["stargazers_count"] for repo in repos)
    panel("stats", "GitHub istatistikleri", [
        (contributions_total, "Yıllık katkı"), (len(repos), "Açık depo"), (stars, "Yıldız")])
    panel("streak", "Katkı serisi · Son 1 yıl", [
        (f"{current} gün", "Güncel seri"), (f"{longest} gün", "En uzun seri")])
    active_days = sum(count > 0 for _, count in days)
    trophies = [(f"{threshold}+ {unit}", caption) for threshold, actual, unit, caption in [
        (5, contributions_total, "katkı", "İlk adımlar"),
        (50, contributions_total, "katkı", "Katkı kilometre taşı"),
        (10, active_days, "aktif gün", "Düzenli katkı"),
        (3, longest, "günlük seri", "Art arda katkı"),
    ] if actual >= threshold]
    panel("trophy", "Trophy · Kilometre taşları",
          trophies or [("—", "Henüz ödül kazanılmadı")])
    languages(repos)
    dashboard()
    recent_activity(events)


if __name__ == "__main__":
    main()
