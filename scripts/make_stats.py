"""Draw stats.svg, streak.svg, and activity.svg from the GitHub API. Needs GITHUB_TOKEN."""
import datetime, json, os, sys, urllib.request

USER = 'Alisa-trigger'
BG, PINK, TEXT, SUB, GRID = '#0a0a0a', '#ffb8d9', '#e8e8e8', '#a6adc8', '#2e2e2e'

QUERY = '''query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes { stargazerCount }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}'''


def graphql(query, variables):
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': query, 'variables': variables}).encode(),
        headers={'Authorization': 'bearer ' + os.environ['GITHUB_TOKEN']},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get('errors'):
        sys.exit(str(body['errors']))
    return body['data']['user']


def fetch():
    return graphql(QUERY, {'login': USER})


def fetch_all_days(created_at, today):
    start_year = int(created_at[:4])
    created_date = created_at[:10]
    aliases = []
    for y in range(start_year, today.year + 1):
        aliases.append(
            f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z") '
            '{ contributionCalendar { weeks { contributionDays { date contributionCount } } } }'
        )
    data = graphql('query($login: String!) { user(login: $login) { ' + ' '.join(aliases) + ' } }', {'login': USER})
    by_date = {}
    for y in range(start_year, today.year + 1):
        for w in data[f'y{y}']['contributionCalendar']['weeks']:
            for d in w['contributionDays']:
                if created_date <= d['date'] <= today.isoformat():
                    by_date[d['date']] = max(by_date.get(d['date'], 0), d['contributionCount'])
    return [(datetime.date.fromisoformat(k), v) for k, v in sorted(by_date.items())]


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'font-family="\'Segoe UI\',Ubuntu,Helvetica,Arial,sans-serif">'
            f'<rect width="{w}" height="{h}" rx="5" fill="{BG}"/>{body}</svg>')


def text(x, y, value, fill=TEXT, size=14, anchor='start', weight=400):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{value}</text>')


def stats_card(u):
    c = u['contributionsCollection']
    contributions = c['contributionCalendar']['totalContributions']
    rows = [
        ('Stars earned', sum(r['stargazerCount'] for r in u['repositories']['nodes'])),
        ('Contributions (last year)', f'{contributions:,}'),
        ('Pull requests', u['pullRequests']['totalCount']),
        ('Issues', u['issues']['totalCount']),
        ('Public repos', u['repositories']['totalCount']),
        ('Followers', u['followers']['totalCount']),
    ]
    body = text(25, 32, 'GitHub Stats', PINK, 18, weight=700)
    for i, (label, value) in enumerate(rows):
        y = 62 + i * 23
        body += f'<circle cx="30" cy="{y - 5}" r="4" fill="{PINK}"/>'
        body += text(44, y, label) + text(375, y, value, anchor='end', weight=700)
    return svg(400, 195, body)


def activity_card(u, count=31):
    weeks = u['contributionsCollection']['contributionCalendar']['weeks']
    days = [d for w in weeks for d in w['contributionDays']][-count:]
    w, h, left, right, top, bottom = 1000, 300, 55, 975, 60, 250
    peak = max(4, max(d['contributionCount'] for d in days))
    peak += -peak % 4  # round up so the four grid labels are whole numbers
    step = (right - left) / max(1, len(days) - 1)
    pts = [(round(left + i * step, 1), round(bottom - d['contributionCount'] / peak * (bottom - top), 1))
           for i, d in enumerate(days)]

    body = text(w / 2, 32, 'Activity', size=18, anchor='middle', weight=700)
    for k in range(5):
        y = bottom - k * (bottom - top) / 4
        body += f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="{GRID}"/>'
        body += text(left - 12, y + 4, peak * k // 4, SUB, 12, 'end')
    line = ' '.join(f'{x},{y}' for x, y in pts)
    body += f'<polygon points="{left},{bottom} {line} {pts[-1][0]},{bottom}" fill="{PINK}" opacity="0.2"/>'
    body += f'<polyline points="{line}" fill="none" stroke="{PINK}" stroke-width="3" stroke-linejoin="round"/>'
    for (x, y), d in zip(pts, days):
        body += f'<circle cx="{x}" cy="{y}" r="4" fill="#ffffff"/>'
        body += text(x, bottom + 22, int(d['date'][-2:]), SUB, 12, 'middle')
    body += text(w / 2, h - 8, 'last 31 days', SUB, 12, 'middle')
    return svg(w, h, body)


def fmt_date(d, ref_year):
    base = d.strftime('%b ') + str(d.day)
    return base if d.year == ref_year else f'{base}, {d.year}'


def fmt_range(start, end, ref_year):
    if not start or not end:
        return ''
    if start == end:
        return fmt_date(start, ref_year)
    return f'{fmt_date(start, ref_year)} - {fmt_date(end, ref_year)}'


def streak_stats(days):
    total = sum(c for _, c in days)
    longest, l_start, l_end = 0, None, None
    run, r_start = 0, None
    for d, c in days:
        if c > 0:
            if run == 0:
                r_start = d
            run += 1
            if run > longest:
                longest, l_start, l_end = run, r_start, d
        else:
            run = 0

    idx = len(days) - 1
    if idx >= 0 and days[idx][1] == 0:
        idx -= 1
    curr, c_start, c_end = 0, None, None
    if idx >= 0 and days[idx][1] > 0:
        c_end = days[idx][0]
        while idx >= 0 and days[idx][1] > 0:
            c_start = days[idx][0]
            curr += 1
            idx -= 1
    return total, (curr, c_start, c_end), (longest, l_start, l_end)


def streak_card(days, created_at, today):
    total, (curr, c_start, c_end), (longest, l_start, l_end) = streak_stats(days)
    created = datetime.date.fromisoformat(created_at[:10])
    total_range = f'{created.strftime("%b ")}{created.day}, {created.year} - Present'
    curr_range = fmt_range(c_start, c_end, today.year) or fmt_date(today, today.year)
    longest_range = fmt_range(l_start, l_end, today.year)

    fire = (
        f'<path d="M 247.5 22 C 243.5 28 239 32 239 37.5 C 239 42.2 242.8 46 247.5 46 '
        f'C 252.2 46 256 42.2 256 37.5 C 256 34.2 254.2 31.3 252.5 29.2 '
        f'C 252.3 31.6 250.8 33.4 249.6 33.9 C 250.8 30.2 250 25.8 247.5 22 Z '
        f'M 247.5 43.2 C 245 43.2 243 41.3 243 38.9 C 243 36.8 244.3 35.1 245.9 33.4 '
        f'C 246 35.2 247 36.2 247.8 36.6 C 248.8 35.4 249.4 33.9 249.5 32.6 '
        f'C 250.9 34.2 252 36.4 252 38.9 C 252 41.3 250 43.2 247.5 43.2 Z" fill="{PINK}"/>'
    )
    body = (
        f'<defs><mask id="ring-gap"><rect width="495" height="195" fill="white"/>'
        f'<ellipse cx="247.5" cy="34" rx="13" ry="17" fill="black"/></mask></defs>'
        f'<line x1="165" y1="28" x2="165" y2="170" stroke="{GRID}" stroke-width="1"/>'
        f'<line x1="330" y1="28" x2="330" y2="170" stroke="{GRID}" stroke-width="1"/>'
        + text(82.5, 76, f'{total:,}', '#ffffff', 28, 'middle', 700)
        + text(82.5, 114, 'Total Contributions', TEXT, 14, 'middle', 400)
        + text(82.5, 142, total_range, SUB, 12, 'middle', 400)
        + f'<circle cx="247.5" cy="71" r="40" fill="none" stroke="{PINK}" stroke-width="5" mask="url(#ring-gap)"/>'
        + fire
        + text(247.5, 81, f'{curr:,}', '#ffffff', 28, 'middle', 700)
        + text(247.5, 140, 'Current Streak', PINK, 14, 'middle', 700)
        + text(247.5, 165, curr_range, SUB, 12, 'middle', 400)
        + text(412.5, 76, f'{longest:,}', '#ffffff', 28, 'middle', 700)
        + text(412.5, 114, 'Longest Streak', TEXT, 14, 'middle', 400)
        + text(412.5, 142, longest_range, SUB, 12, 'middle', 400)
    )
    return svg(495, 195, body)


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    today = datetime.datetime.now(datetime.timezone.utc).date()
    try:
        user = fetch()
        days = fetch_all_days(user['createdAt'], today)
    except BaseException as e:
        detail = e.read().decode() if hasattr(e, 'read') else ''
        message = ' '.join(f'{e!r} {detail}'.split())
        print('::error::' + message.replace('%', '%25'))
        raise
    cards = (
        ('stats.svg', stats_card(user)),
        ('streak.svg', streak_card(days, user['createdAt'], today)),
        ('activity.svg', activity_card(user)),
    )
    for name, content in cards:
        with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
            f.write(content)
