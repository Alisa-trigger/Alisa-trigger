"""Draw stats.svg and activity.svg from the GitHub API. Needs GITHUB_TOKEN."""
import json, os, sys, urllib.request

USER = 'Alisa-trigger'
BG, PINK, TEXT, SUB, GRID = '#0a0a0a', '#ffb8d9', '#e8e8e8', '#a6adc8', '#2e2e2e'

QUERY = '''query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes { stargazerCount }
    }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}'''


def fetch():
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': QUERY, 'variables': {'login': USER}}).encode(),
        headers={'Authorization': 'bearer ' + os.environ['GITHUB_TOKEN']},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get('errors'):
        sys.exit(str(body['errors']))
    return body['data']['user']


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'font-family="\'Segoe UI\',Ubuntu,Helvetica,Arial,sans-serif">'
            f'<rect width="{w}" height="{h}" rx="5" fill="{BG}"/>{body}</svg>')


def text(x, y, value, fill=TEXT, size=14, anchor='start', weight=400):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{value}</text>')


def stats_card(u):
    c = u['contributionsCollection']
    commits = c['totalCommitContributions'] + c['restrictedContributionsCount']
    rows = [
        ('Stars earned', sum(r['stargazerCount'] for r in u['repositories']['nodes'])),
        ('Commits (last year)', f'{commits:,}'),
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


if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    try:
        user = fetch()
    except BaseException as e:
        detail = e.read().decode() if hasattr(e, 'read') else ''
        message = ' '.join(f'{e!r} {detail}'.split())
        print('::error::' + message.replace('%', '%25'))
        raise
    for name, card in (('stats.svg', stats_card), ('activity.svg', activity_card)):
        with open(os.path.join(out, name), 'w', encoding='utf-8') as f:
            f.write(card(user))
