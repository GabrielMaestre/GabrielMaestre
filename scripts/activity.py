"""Gera o painel com a atividade pública indexada pela busca do GitHub."""
import datetime as dt
import json
import os
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

USER = 'GabrielMaestre'
OUTPUT = Path(__file__).resolve().parents[1] / 'assets/activity.svg'


def search(endpoint, query, count_only=False):
    # A busca de commits considera a branch padrão de cada repositório.
    items = []
    for page in range(1, 11):
        params = urlencode(dict(q=f'is:public {query}', page=page, per_page=100))
        headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'github-profile-activity'}
        if token := os.getenv('GITHUB_TOKEN'):
            headers['Authorization'] = f'Bearer {token}'
        request = Request(f'https://api.github.com/search/{endpoint}?{params}', headers=headers)
        with urlopen(request, timeout=30) as response:
            result = json.load(response)
        if result['incomplete_results']:
            raise RuntimeError('Busca incompleta no GitHub')
        if count_only:
            return result['total_count']
        items.extend(result['items'])
        if len(items) == result['total_count']:
            if len({item['html_url'] for item in items}) != len(items):
                raise RuntimeError('A paginação retornou itens duplicados')
            return items
    raise RuntimeError('A busca excedeu o limite de 1.000 resultados. Divida o período.')


def collect():
    author = f'author:{USER}'
    return dict(
        commits=[i['commit']['author']['date'] for i in search('commits', author)],
        prs=[i['created_at'] for i in search('issues', author + ' is:pr')],
        issues=[i['created_at'] for i in search('issues', author + ' is:issue')],
        reviews=search('issues', f'is:pr reviewed-by:{USER}', count_only=True),
    )


def render(commits, prs, issues, reviews):
    counts = Counter(dt.datetime.fromisoformat(date).astimezone(dt.timezone.utc).year
                     for date in commits + prs + issues)
    year = dt.datetime.now(dt.timezone.utc).year
    years = range(min(counts, default=year), year + 1)
    peak = max(counts.values(), default=1)
    step = 840 / len(years)
    width = min(68, step * 0.66)
    metrics = [('Commits', len(commits)), ('PRs criados', len(prs)),
               ('Issues criadas', len(issues)), ('PRs revisados', reviews)]
    title = ' · '.join(f'{n} {label}' for label, n in metrics)
    svg = [f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="340" viewBox="0 0 900 340" role="img" aria-labelledby="title desc">
  <title id="title">{title}</title>
  <desc id="desc">Atividade pública por ano. {', '.join(f'{y}: {counts[y]}' for y in years)}.</desc>
  <defs>
    <linearGradient id="bar" x2="0" y2="1">
      <stop stop-color="#5aead5"/>
      <stop offset="1" stop-color="#4391ec"/>
    </linearGradient>
  </defs>
  <rect width="900" height="340" rx="18" fill="#0d1c31"/>
  <g font-family="Arial, Liberation Sans, sans-serif" fill="#edf4ff" text-anchor="middle">"""]
    for index, (label, value) in enumerate(metrics):
        x = 112 + index * 225
        svg.append(f'    <text x="{x}" y="52" font-size="36" font-weight="bold">{value}</text>')
        svg.append(f'    <text x="{x}" y="80" font-size="19" fill="#b9d1e9">{label}</text>')
    svg.append('    <path d="M32 104H868 M32 284H868" stroke="#314760"/>')
    svg.append('    <text x="450" y="134" font-size="18" fill="#bed5ed">Contribuições públicas por ano · commits, PRs e issues</text>')
    for index, y in enumerate(years):
        x = 30 + step * (index + 0.5)
        height = 115 * counts[y] / peak
        svg.append(f'    <rect x="{x-width/2:g}" y="{284-height:g}" width="{width:g}" height="{height:g}" rx="3" fill="url(#bar)"/>')
        svg.append(f'    <text x="{x:g}" y="{274-height:g}" font-size="18" font-weight="bold">{counts[y]}</text>')
        svg.append(f'    <text x="{x:g}" y="316" font-size="18" fill="#b9d1e9">{y}</text>')
    return '\n'.join([*svg, '  </g>', '</svg>', ''])


if __name__ == '__main__':
    OUTPUT.write_text(render(**collect()), encoding='utf-8')
