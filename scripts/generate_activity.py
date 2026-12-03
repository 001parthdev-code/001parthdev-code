
import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

USERNAME = "001parthdev-code"
API_URL = "https://api.github.com/graphql"
OUTPUT = Path("assets/activity.svg")

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_contributions():
    token = os.environ["GH_TOKEN"]

    now = datetime.now(timezone.utc)
    start = now.replace(
        hour=0, minute=0, second=0, microsecond=0
    ) - timedelta(days=29)

    payload = {
        "query": QUERY,
        "variables": {
            "login": USERNAME,
            "from": start.isoformat(),
            "to": now.isoformat(),
        },
    }

    request = Request(
        API_URL,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "Architectural-Noir",
        },
        method="POST",
    )

    with urlopen(request, timeout=30) as response:
        result = json.load(response)

    if result.get("errors"):
        raise RuntimeError("GitHub GraphQL request failed")

    user = result["data"]["user"]

    if user is None:
        raise RuntimeError("GitHub user not found")

    calendar = user["contributionsCollection"][
        "contributionCalendar"
    ]

    days = sorted(
        [
            day
            for week in calendar["weeks"]
            for day in week["contributionDays"]
            if start.date().isoformat()
            <= day["date"]
            <= now.date().isoformat()
        ],
        key=lambda day: day["date"],
    )

    if len(days) != 30 or len({d["date"] for d in days}) != 30:
        raise RuntimeError("Incomplete contribution data")

    if any(
        type(d["contributionCount"]) is not int
        or d["contributionCount"] < 0
        for d in days
    ):
        raise RuntimeError("Invalid contribution count")

    return days


def generate_svg(days):
    counts = [d["contributionCount"] for d in days]

    total = sum(counts)
    peak = max(counts)
    active = sum(count > 0 for count in counts)

    width = 1000
    height = 340

    left = 65
    right = 965
    top = 115
    bottom = 270

    chart_height = bottom - top
    chart_width = right - left

    step = max(1, math.ceil(peak / 4))
    maximum = step * 4

    spacing = chart_width / len(days)
    bar_width = spacing * 0.65

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" '
        f'font-family="monospace">',

        '<rect width="100%" height="100%" '
        'rx="6" fill="#0b0d10"/>',

        '<rect x="1" y="1" width="998" height="338" '
        'rx="6" fill="none" stroke="#30343b"/>',

        '<text x="30" y="30" fill="#9297a3" '
        'font-size="12">SYSTEM / DEVELOPMENT TELEMETRY</text>',

        '<text x="970" y="30" fill="#9297a3" '
        'font-size="12" text-anchor="end">30D WINDOW</text>',

        f'<text x="30" y="68" fill="#e4e4e7" '
        f'font-size="24">{total}</text>',

        '<text x="30" y="88" fill="#9297a3" '
        'font-size="11">CONTRIBUTIONS</text>',

        f'<text x="360" y="68" fill="#e4e4e7" '
        f'font-size="24">{active}/30</text>',

        '<text x="360" y="88" fill="#9297a3" '
        'font-size="11">ACTIVE DAYS</text>',

        f'<text x="700" y="68" fill="#e4e4e7" '
        f'font-size="24">{peak}</text>',

        '<text x="700" y="88" fill="#9297a3" '
        'font-size="11">PEAK DAILY ACTIVITY</text>',
    ]

    # Horizontal grid and axis labels.
    for i in range(5):
        value = step * i
        y = bottom - chart_height * i / 4

        svg.append(
            f'<line x1="{left}" y1="{y}" '
            f'x2="{right}" y2="{y}" '
            'stroke="#272b31" stroke-dasharray="3 5"/>'
        )

        svg.append(
            f'<text x="{left - 12}" y="{y + 4}" '
            f'fill="#777d88" font-size="11" '
            f'text-anchor="end">{value}</text>'
        )

    # Contribution bars.
    for i, count in enumerate(counts):
        x = left + i * spacing + (spacing - bar_width) / 2
        bar_height = count / maximum * chart_height
        y = bottom - bar_height

        color = (
            "#d4d4d8"
            if count == peak and peak > 0
            else "#717782"
        )

        if count:
            svg.append(
                f'<rect x="{x:.2f}" y="{y:.2f}" '
                f'width="{bar_width:.2f}" '
                f'height="{bar_height:.2f}" '
                f'rx="1" fill="{color}"/>'
            )

        if i in (0, 7, 14, 21, 29):
            date = datetime.fromisoformat(
                days[i]["date"]
            ).strftime("%d %b")

            svg.append(
                f'<text x="{x + bar_width / 2:.2f}" '
                f'y="290" fill="#9297a3" '
                f'font-size="10" '
                f'text-anchor="middle">{date}</text>'
            )

    svg.extend([
        '<line x1="30" y1="307" x2="970" y2="307" '
        'stroke="#30343b"/>',

        '<text x="30" y="325" fill="#777d88" '
        'font-size="10">SOURCE: GITHUB GRAPHQL API</text>',

        f'<text x="970" y="325" fill="#777d88" '
        f'font-size="10" text-anchor="end">'
        f'WINDOW END: {days[-1]["date"]} UTC</text>',

        '</svg>',
    ])

    return "\n".join(svg)


def main():
    days = fetch_contributions()
    content = generate_svg(days)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    temporary = OUTPUT.with_suffix(".svg.tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(OUTPUT)

    print(f"Generated {OUTPUT}")


if __name__ == "__main__":
    main()
