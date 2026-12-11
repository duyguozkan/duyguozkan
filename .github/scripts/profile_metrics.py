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


def svg(name, title, width, height, body):
    OUT.mkdir(parents=True, exist_ok=True)
    svg_text = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">'
        f'<title>{escape(title)}</title><rect x="1" y="1" width="{width-2}" height="{height-2}" rx="16" fill="#101d34" stroke="#245782"/>'
        '<g font-family="system-ui,sans-serif">'
        + label(24, 34, title, 20, BLUE) + body + '</g></svg>\n'
    )
    (OUT / f"{name}.svg").write_text(svg_text, encoding="utf-8")


def contributions(days):
    start = days[0][0] - timedelta(days=(days[0][0].weekday() + 1) % 7)
    blocks = []
    for day, count in days:
        week, weekday = divmod((day - start).days, 7)
        x = 75 + week * 13 - weekday * 7
        y = 78 + week * .6 + weekday * 10
        height = min(58, round(11 * math.log2(count + 1)))
        top = y - height
        color = GOLD if count >= 10 else BLUE if count else "#263b58"
        sides = ""
        if height:
            sides = (f'<path fill="#15729f" d="M{x},{top+7}l6,-3v{height}l-6,3z"/>'
                     f'<path fill="#215281" d="M{x},{top+7}l-6,-3v{height}l6,3z"/>')
        blocks.append(f'<g><title>{day.isoformat()} · {count} katkı</title>{sides}'
                      f'<path fill="{color}" d="M{x},{top+1}l6,3 -6,3 -6,-3z"/></g>')
    interval = f"{days[0][0]:%d.%m.%Y} – {days[-1][0]:%d.%m.%Y}"
    svg("contributions-3d", "3D katkı takvimi", WIDTH, 218,
        "".join(blocks) + label(24, 197, f"{interval} · Sütun yüksekliği günlük katkıyı gösterir", 13))

    recent = days[-30:]
    maximum = max(1, *(count for _, count in recent))
    bars = []
    for index, (day, count) in enumerate(recent):
        height = max(2, round(count / maximum * 84))
        color = GOLD if count == maximum else BLUE if count else "#263b58"
        bars.append(f'<rect x="{25 + index * 26}" y="{145-height}" width="17" height="{height}" rx="3" fill="{color}">'
                    f'<title>{day.isoformat()} · {count} katkı</title></rect>')
    svg("activity", "Aktivite grafiği · Son 30 gün", WIDTH, 192, "".join(bars)
        + label(24, 173, recent[0][0].strftime("%d.%m"))
        + label(766, 173, recent[-1][0].strftime("%d.%m")))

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


def panel(name, title, values, width=WIDTH):
    step = (width - 48) / len(values)
    body = ""
    for index, (value, caption) in enumerate(values):
        x = round(24 + step * index)
        body += label(x, 79, value, 24, GOLD) + label(x, 106, caption, 13)
    svg(name, title, width, 129, body)


def languages(repos):
    totals = Counter()
    for repo in repos:
        if repo["fork"] or repo["private"] or not repo["language"]:
            continue
        totals.update(json.loads(fetch(repo["languages_url"])))
    total = sum(totals.values())
    if not total:
        svg("languages", "Programlama dili dağılımı", WIDTH, 105,
            label(24, 73, "Herkese açık kaynak kodu olan depolarda ölçülebilir dil verisi bulunamadı."))
        return
    colors = [BLUE, GOLD, "#5985e6", "#56d8c1", "#adbcf8", "#7c8ea8"]
    top = totals.most_common(5)
    if remainder := total - sum(count for _, count in top):
        top.append(("Diğer", remainder))
    x = 24
    body = ""
    for index, (language, count) in enumerate(top):
        share = count / total
        length = 792 * share
        body += (f'<rect x="{x:.2f}" y="54" width="{length:.2f}" height="14" fill="{colors[index]}"/>'
                 + label(24 + (index % 3) * 264, 96 + (index // 3) * 26,
                         f"{language} · %{share * 100:.1f}", 14, colors[index]))
        x += length
    svg("languages", "Programlama dili dağılımı · Herkese açık depolar", WIDTH, 147, body)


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
    body = "".join(label(24, 69 + index * 27, f"{day}  ·  {action}  ·  {repo[:69]}", 14)
                   for index, (day, repo, action) in enumerate(entries))
    if not entries:
        body = label(24, 69, "GitHub akışında gösterilebilecek yakın tarihli herkese açık etkinlik yok.", 14)
    svg("recent-activity", "Son herkese açık GitHub aktiviteleri", WIDTH, 68 + max(1, len(entries)) * 27, body)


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
        (contributions_total, "Son 1 yıldaki katkı"), (len(repos), "Herkese açık depo"), (stars, "Alınan yıldız")])
    panel("streak", "Katkı serisi · Son 1 yıl", [
        (f"{current} gün", "Güncel seri"), (f"{longest} gün", "En uzun seri")])
    active_days = sum(count > 0 for _, count in days)
    trophies = [(f"{threshold}+ {unit}", caption) for threshold, actual, unit, caption in [
        (5, contributions_total, "katkı", "İlk adımlar"),
        (50, contributions_total, "katkı", "Katkı kilometre taşı"),
        (10, active_days, "aktif gün", "Düzenli katkı"),
        (3, longest, "günlük seri", "Art arda katkı"),
    ] if actual >= threshold]
    panel("trophy", "Trophy · Profil kilometre taşları",
          trophies or [("—", "İlk kilometre taşı henüz kazanılmadı")])
    languages(repos)
    recent_activity(events)


if __name__ == "__main__":
    main()
