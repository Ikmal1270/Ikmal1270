"""Draws the profile's contribution skyline: an animated 3D bar chart of the last
year of contributions, in the MNI purple, with a stats panel beside it.

Runs in GitHub Actions with only the Python standard library:
    GITHUB_TOKEN=... LOGIN=Ikmal1270 python skyline.py dist
Set MOCK=1 to draw from made-up data instead of the GitHub API.
"""
import datetime as dt
import html
import json
import math
import os
import random
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else 'dist'
LOGIN = os.environ.get('LOGIN', 'Ikmal1270')

QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}"""


def fetch():
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': QUERY, 'variables': {'login': LOGIN}}).encode(),
        headers={'Authorization': f"bearer {os.environ['GITHUB_TOKEN']}", 'Content-Type': 'application/json'})
    data = json.load(urllib.request.urlopen(req))
    cal = data['data']['user']['contributionsCollection']['contributionCalendar']
    return [[(d['date'], d['contributionCount'], d['weekday']) for d in w['contributionDays']] for w in cal['weeks']]


def mock():
    random.seed(4)
    end = dt.date(2026, 12, 3)
    start = end - dt.timedelta(days=end.weekday() + 1 + 52 * 7)
    weeks, day = [], start
    while day <= end:
        week = []
        for _ in range(7):
            if day > end:
                break
            busy = 0.15 if day.month < 5 else 0.55
            n = random.choice([1, 1, 2, 2, 3, 4, 6, 9]) if random.random() < busy else 0
            week.append((day.isoformat(), n, (day.weekday() + 1) % 7))
            day += dt.timedelta(days=1)
        weeks.append(week)
    return weeks


def stats(weeks):
    days = [d for w in weeks for d in w]
    total = sum(c for _, c, _ in days)
    longest = run = 0
    for _, c, _ in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    for i, (_, c, _) in enumerate(reversed(days)):
        if c:
            current += 1
        elif i > 0:  # today may still be empty
            break
    best = max(days, key=lambda d: d[1])
    per_wd = [0] * 7
    for _, c, wd in days:
        per_wd[wd] += c
    names = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
    best_date = dt.date.fromisoformat(best[0])
    return dict(total=total, longest=longest, current=current, best=best[1],
                best_on=f'{best_date.day} {best_date:%b}', weekday=names[per_wd.index(max(per_wd))])


THEMES = {
    'dark': dict(bg='#0E0D13', bg2='#15131D', line='#2A2736', line2='#383447', tile='#1F1C29', ink='#F3F2F7',
                 soft='#C9C6D3', muted='#8E8A9C', accent='#A78BFA', mark='#6D2CD9', grid='#ffffff', gridop=.05,
                 levels=['#211E2C', '#3E2C74', '#5B3BB0', '#7C4DEB', '#A78BFA'], shade=(.72, .52), scan='#ffffff'),
    'light': dict(bg='#FBFAFE', bg2='#F2EFFA', line='#E6E2F0', line2='#D6D0E6', tile='#F4F2FA', ink='#15141A',
                  soft='#3B3846', muted='#6B6779', accent='#6D2CD9', mark='#6D2CD9', grid='#15141A', gridop=.06,
                  levels=['#E6E1F3', '#D3C2F5', '#B394EC', '#8B5CF6', '#6D2CD9'], shade=(.82, .66), scan='#ffffff'),
}

FF = {'display': "Archivo,'Segoe UI',Arial,sans-serif", 'sans': "PlexSans,'Segoe UI',Arial,sans-serif",
      'sansb': "PlexSansB,'Segoe UI',Arial,sans-serif", 'mono': 'PlexMono,Consolas,Menlo,monospace'}


def shade(hexc, k):
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return '#%02x%02x%02x' % (int(r * k), int(g * k), int(b * k))


def text(x, y, s, font, size, fill, anchor='start', extra=''):
    a = f' text-anchor="{anchor}"' if anchor != 'start' else ''
    return f'<text x="{x:.1f}" y="{y:.1f}"{a} style="font-family:{FF[font]};font-size:{size}px" fill="{fill}"{extra}>{html.escape(s)}</text>'


def draw(weeks, st, theme):
    t = THEMES[theme]
    W, H = 1200, 440
    EW, ED = (13.4, -4.5), (8.6, 8.6)   # screen vectors for one week and one weekday
    OX, OY = 52, 318
    GAP = .8
    maxc = max([c for w in weeks for _, c, _ in w] + [1])
    cells = []
    for wi, week in enumerate(weeks):
        for date, c, wd in week:
            x = OX + wi * EW[0] + wd * ED[0]
            y = OY + wi * EW[1] + wd * ED[1]
            h = 0 if c == 0 else 7 + 62 * math.sqrt(c / maxc)
            lvl = 0 if c == 0 else min(4, 1 + int(4 * c / (maxc + 1e-9) - 1e-9)) if maxc > 1 else 1
            cells.append((y, x, h, lvl, wi, wd, c, date))
    cells.sort()
    ew = (EW[0] * GAP, EW[1] * GAP)
    ed = (ED[0] * GAP, ED[1] * GAP)

    def pts(P, h):
        return ' '.join(f'{px:.1f},{py - h:.1f}' for px, py in P)

    body, T = [], 2.2
    for y, x, h, lvl, wi, wd, c, date in cells:
        A = (x, y); B = (x + ew[0], y + ew[1]); C = (B[0] + ed[0], B[1] + ed[1]); D = (x + ed[0], y + ed[1])
        col = t['levels'][lvl]
        if h == 0:
            body.append(f'<polygon points="{pts([A, B, C, D], 0)}" fill="{col}"/>')
            continue
        delay = wi * .03 + wd * .02
        kt = f'0;{delay / (delay + .8):.3f};1'
        faces = [([D, C], shade(col, t['shade'][0])), ([B, C], shade(col, t['shade'][1]))]
        grp = [f'<g><title>{c} contribution{"s" if c != 1 else ""} on {date}</title>']
        for (p, q), fc in faces:
            flat, full = pts([p, q, q, p], 0), f'{pts([p, q], 0)} {pts([q, p], h)}'
            grp.append(f'<polygon points="{full}" fill="{fc}"><animate attributeName="points" values="{flat};{flat};{full}" keyTimes="{kt}" dur="{delay + .8:.2f}s" calcMode="spline" keySplines="0 0 1 1;.2 .8 .2 1" fill="freeze"/></polygon>')
        top0, top = pts([A, B, C, D], 0), pts([A, B, C, D], h)
        grp.append(f'<polygon points="{top}" fill="{col}"><animate attributeName="points" values="{top0};{top0};{top}" keyTimes="{kt}" dur="{delay + .8:.2f}s" calcMode="spline" keySplines="0 0 1 1;.2 .8 .2 1" fill="freeze"/></polygon>')
        # a light that sweeps across the tops every few seconds, like a scan
        s0 = T + wi * .045
        grp.append(f'<polygon points="{top}" fill="{t["scan"]}" fill-opacity="0"><animate attributeName="fill-opacity" values="0;.55;0" dur="1.1s" begin="{s0:.2f}s;scan.end+{wi * .045:.2f}s" /></polygon>')
        grp.append('</g>')
        body.append(''.join(grp))
    # the clock that repeats the scan
    clock = f'<rect width="0" height="0"><animate id="scan" attributeName="x" values="0;0" dur="7s" begin="{T:.1f}s;scan.end"/></rect>'
    # month labels along the front edge
    starts, last = [], None
    for wi, week in enumerate(weeks):
        m = dt.date.fromisoformat(week[0][0]).strftime('%b')
        if m != last:
            starts.append((wi, m))
        last = m
    labels = []
    for k, (wi, m) in enumerate(starts):
        nxt = starts[k + 1][0] if k + 1 < len(starts) else len(weeks)
        if nxt - wi < 3:  # a month that only just begins at the edge would crowd its neighbour
            continue
        x = OX + wi * EW[0] + 7 * ED[0]
        y = OY + wi * EW[1] + 7 * ED[1] + 16
        labels.append(text(x, y, m, 'mono', 12, t['muted']))

    # stats panel
    PX = 862
    panel = [f'<rect x="{PX}" y="28" width="310" height="384" rx="16" fill="{t["tile"]}" fill-opacity=".55" stroke="{t["line"]}"/>',
             text(PX + 26, 64, 'LAST 12 MONTHS', 'mono', 12.5, t['muted'], extra=' letter-spacing="1.5"'),
             text(PX + 24, 128, f'{st["total"]:,}', 'display', 60, t['ink']),
             text(PX + 26, 156, 'contributions', 'sans', 16, t['soft'])]
    tiles = [('Current streak', f'{st["current"]} day{"s" if st["current"] != 1 else ""}'),
             ('Longest streak', f'{st["longest"]} day{"s" if st["longest"] != 1 else ""}'),
             ('Best day', st['best_on'], f'{st["best"]} contributions'),
             ('Most active', st['weekday'], 'day of the week')]
    for i, (k, v, *sub) in enumerate(tiles):
        tx, ty = PX + 18 + (i % 2) * 142, 188 + (i // 2) * 106
        panel.append(f'<rect x="{tx}" y="{ty}" width="132" height="92" rx="12" fill="{t["bg"]}" stroke="{t["line2"]}"/>')
        panel.append(f'<rect x="{tx + 14}" y="{ty + 16}" width="3" height="14" rx="1.5" fill="{t["mark"]}"/>')
        panel.append(text(tx + 24, ty + 28, k, 'sans', 12.5, t['muted']))
        panel.append(text(tx + 14, ty + (58 if sub else 64), v, 'sansb', 19 if len(v) < 11 else 16, t['ink']))
        if sub:
            panel.append(text(tx + 14, ty + 78, sub[0], 'sans', 12, t['muted']))

    legend = [text(OX, 412, 'Less', 'mono', 12, t['muted'])]
    for i, col in enumerate(t['levels']):
        legend.append(f'<rect x="{OX + 40 + i * 20}" y="401" width="14" height="14" rx="3" fill="{col}"/>')
    legend.append(text(OX + 146, 412, 'More', 'mono', 12, t['muted']))

    fonts = open(os.path.join(HERE, 'fonts.css')).read()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{st["total"]} contributions in the last year, drawn as a 3D bar chart">'
            f'<title>{st["total"]} contributions in the last year</title><style>{fonts}</style>'
            f'<defs><pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.2" fill="{t["grid"]}" fill-opacity="{t["gridop"]}"/></pattern>'
            f'<linearGradient id="bgg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t["bg"]}"/><stop offset="1" stop-color="{t["bg2"]}"/></linearGradient>'
            f'<radialGradient id="glow"><stop offset="0" stop-color="{t["mark"]}" stop-opacity=".22"/><stop offset="1" stop-color="{t["mark"]}" stop-opacity="0"/></radialGradient>'
            f'<clipPath id="clip"><rect width="{W}" height="{H}" rx="18"/></clipPath></defs>'
            f'<g clip-path="url(#clip)"><rect width="{W}" height="{H}" fill="url(#bgg)"/><rect width="{W}" height="{H}" fill="url(#dots)"/>'
            f'<ellipse cx="460" cy="230" rx="460" ry="200" fill="url(#glow)"/></g>'
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="none" stroke="{t["line"]}"/>'
            f'{clock}{"".join(body)}{"".join(labels)}{"".join(legend)}{"".join(panel)}</svg>')


if __name__ == '__main__':
    weeks = mock() if os.environ.get('MOCK') else fetch()
    st = stats(weeks)
    os.makedirs(OUT, exist_ok=True)
    for theme in THEMES:
        with open(os.path.join(OUT, f'skyline-{theme}.svg'), 'w') as fh:
            fh.write(draw(weeks, st, theme))
    print(json.dumps(st))
