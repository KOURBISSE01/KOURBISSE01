"""Regenerate the profile SVGs from GitHub's GraphQL API using gh."""

from collections import Counter
from html import escape
from pathlib import Path
import json
import subprocess


IMAGES = Path(__file__).resolve().parent / 'images'
QUERY = '''query($cursor: String) {
  user(login: "KOURBISSE01") {
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions
      totalRepositoriesWithContributedCommits
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionLevel } }
      }
    }
    repositories(first: 100, after: $cursor, privacy: PUBLIC,
                 ownerAffiliations: OWNER, isFork: false) {
      pageInfo { endCursor hasNextPage }
      nodes { languages(first: 100) { edges { size node { name } } } }
    }
  }
}'''
COLORS = ['#60e3c5', '#ffbf81', '#92bcff', '#ff9985', '#c9acff', '#96dce9']


def github_data():
    languages = Counter()
    command = ['gh', 'api', 'graphql', '-f', 'query=' + QUERY]
    cursor = []
    while True:
        user = json.loads(subprocess.check_output(command + cursor))['data']['user']
        repos = user['repositories']
        for repo in repos['nodes']:
            for edge in repo['languages']['edges']:
                languages[edge['node']['name']] += edge['size']
        if not repos['pageInfo']['hasNextPage']:
            break
        cursor = ['-f', 'cursor=' + repos['pageInfo']['endCursor']]
    languages.pop('Jupyter Notebook', None)
    return user['contributionsCollection'], languages


def svg(name, title, width, height, body):
    (IMAGES / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" font-family="monospace">\n'
        f'<title>{escape(title)}</title>\n' + '\n'.join(body) + '\n</svg>\n', encoding='utf-8')


def text(x, y, value, size=14, color='#e5f2ff', anchor='start'):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'fill="{color}">{escape(str(value))}</text>')


def card(filename, title, footer, lines):
    svg(filename, title, 400, 236, [
        '<rect width="400" height="236" rx="6" fill="#0c1c32"/>',
        text(18, 32, title, 18, COLORS[0]),
        '<path d="M18 46H382" stroke="#325471"/>',
        *lines, text(18, 218, footer, 11, '#b4c9df')])


def stats(data, languages):
    calendar = data['contributionCalendar']
    weeks = calendar['weeks']
    last = weeks[-1]['contributionDays'][-1]['date']
    rows = [('Contributions', calendar['totalContributions']),
            ('Commits', data['totalCommitContributions']),
            ('Dépôts avec des commits', data['totalRepositoriesWithContributedCommits']),
            ('Pull requests', data['totalPullRequestContributions'])]
    lines = []
    for i, (label, value) in enumerate(rows):
        y = 76 + i * 36
        lines.extend([text(18, y, label), text(382, y, value, 17, COLORS[i], 'end')])
    card('github-stats.svg', 'Mes 12 derniers mois', 'Mise à jour · ' + last, lines)

    lines = []
    total = sum(languages.values())
    top = languages.most_common(5)
    if len(languages) > 5:
        top.append(('Autres', total - sum(size for _, size in top)))
    for i, (label, size) in enumerate(top):
        y = 69 + i * 23
        share = size / total
        percentage = f'{share:.1%}'.replace('.', ',')
        lines.extend([text(18, y, label, 13), text(382, y, percentage, 13, COLORS[i], 'end'),
                      f'<path d="M159 {y-5}h150" stroke="#203b54" stroke-width="7"/>',
                      f'<path d="M159 {y-5}h{150*share:.2f}" stroke="{COLORS[i]}" stroke-width="7"/>'])
    card('top-langs.svg', 'Langages · volume de code',
         'Dépôts publics · hors forks et notebooks', lines)


def activity(weeks):
    levels = {'NONE': '#243e58', 'FIRST_QUARTILE': '#227c7e', 'SECOND_QUARTILE': '#29ae99',
              'THIRD_QUARTILE': '#61e3c6', 'FOURTH_QUARTILE': '#c3ffde'}
    width = len(weeks) * 15 + 21
    body = [f'<rect width="{width}" height="126" rx="6" fill="#0c1c32"/>']
    paths = {level: [] for level in levels}
    route = []
    for x, week in enumerate(weeks):
        days = week['contributionDays']
        offset = 7 - len(days) if x == 0 else 0
        rows = []
        for y, day in enumerate(days, offset):
            paths[day['contributionLevel']].append(f'M{12+x*15} {12+y*15}h12v12h-12z')
            if day['contributionLevel'] != 'NONE':
                rows.append(y)
        if rows:
            route.append((x, rows))
    for level, squares in paths.items():
        if squares:
            body.append(f'<path fill="{levels[level]}" d="{"".join(squares)}"/>')

    # Traverse occupied columns, visiting every active day without hiding the calendar.
    y = 3
    path = 'M-18 63'
    for x, rows in route:
        if abs(rows[-1] - y) < abs(rows[0] - y):
            rows.reverse()
        path += f'H{18+15*x}V{18+15*rows[0]}V{18+15*rows[-1]}'
        y = rows[-1]
    path += f'H{width+100}'
    body.extend(['<style>@media(prefers-reduced-motion:reduce){.snake{display:none}}</style>',
                 '<g class="snake">'])
    for i, color in reversed(list(enumerate(['#ffdc9b', '#ffb476', '#ff9874', '#d67566', '#af6761']))):
        body.append(f'<g><rect x="-6" y="-6" width="12" height="12" fill="{color}"/>')
        if i == 0:
            body.append('<path d="M1 -4h3v3H1zM1 1h3v3H1z" fill="#0c1c32"/>')
        body.append(f'<animateMotion path="{path}" rotate="auto" dur="24s" begin="{-1+i*0.19:.2f}s" '
                    'repeatCount="indefinite"/></g>')
    body.append('</g>')
    svg('activite.svg', 'Contributions GitHub', width, 126, body)


if __name__ == '__main__':
    data, languages = github_data()
    stats(data, languages)
    activity(data['contributionCalendar']['weeks'])
