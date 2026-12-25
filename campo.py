"""Visualizzazioni SVG autonome per Streamlit e per i report scaricati."""

import math

import numpy as np
import pandas as pd

from analytics import DATA, LABELS, players, with_npxga
from report import (
    shot_tip, with_fixtures, panel, grid, table, legend,
    fmt, e, kpis, bar, delta, pitch, date, shot_summary
)


# ============================================================
# CONFIGURAZIONE
# ============================================================

BLUE = '#057cae'
TEAL = '#008778'
ORANGE = '#d87c37'
RED = '#bb5040'
SLATE = '#647d8e'
NAVY = '#153d57'

EMPTY = '<div class="blank">Nessun evento nel filtro selezionato</div>'

FILTERS = {
    'Tutti su azione': 'open_pass',
    'Progressivi': 'prog',
    'Progressivi V9': 'prog20',
    'In avanti': 'forward',
    'Lanci': 'long',
    'Cross': 'cross',
    'Scarichi': 'cutback',
    'Filtranti': 'through',
    'Cambi di gioco': 'switch',
    'Ingressi ultimo terzo': 'final',
    'In area': 'pass_box',
    'Zona 14': 'zone14',
    'Passaggi chiave': 'keypass',
    'Buildup': 'build',
    'Da fermo': 'restart',
    'Tutti incluse riprese': 'all'
}

VIEWS = [
    'Panoramica',
    'Passaggi',
    'Valore e Buildup',
    'Tiri e porta',
    'Dribbling e conduzioni',
    'Difesa',
    'Transizioni',
    'Piazzati'
]

LINEUPS = [
    'Con sostituzioni',
    'Solo titolari',
    'Fino al primo cambio'
]


# ============================================================
# LETTURA DATI
# ============================================================

def read_field(season, ids, l, path=None):

    file_path = path or DATA / season / 'campo.parquet'

    d = pd.read_parquet(
        file_path,
        filters=[('match_id', 'in', list(ids))]
    )

    names = (
        l.drop_duplicates('player_id')
        .set_index('player_id')
        .player_name
    )

    d['player_name'] = d.player_id.map(names).fillna('N.d.')
    d['ok'] = d.outcome.eq(1)

    d['prog20'] = (
        d.open_pass &
        (d.end_x - d.x >= 20 - 1e-5)
    )

    d['build'] = d.buildup.gt(0)
    d['all'] = d.type_id.eq(1)

    d['xg_npxg'] = d.xg.where(
        ~d.penalty,
        0
    )

    # Mantiene gli eventi fino alla prima sostituzione
    # per ogni squadra e partita.
    substitutions = d.type_id.isin([18, 19])

    first_sub_seen = substitutions.groupby(
        [d.match_id, d.team_id]
    ).cummax()

    d['before_sub'] = ~first_sub_seen

    fixtures_path = file_path.with_name('squadre.parquet')

    fixtures = pd.read_parquet(
        fixtures_path,
        columns=[
            'match_id',
            'team',
            'opp',
            'home',
            'date'
        ]
    )

    return with_fixtures(d, fixtures)


# ============================================================
# SVG E CAMPO
# ============================================================

def svg(text, width=560, height=383):

    return (
        f'<svg role="img" aria-label="{e(text)}" '
        f'class="viz" viewBox="0 0 {width} {height}" '
        'xmlns="http://www.w3.org/2000/svg">'
    )


def label(x, y, s, color=SLATE, size=12, anchor='middle'):

    return (
        f'<text x="{x:.1f}" y="{y:.1f}" '
        f'text-anchor="{anchor}" '
        f'style="font-size:{size}px;fill:{color};font-weight:500">'
        f'{e(s)}</text>'
    )


def surface(content, under='', hint='Direzione di gioco', color=BLUE):

    return svg('Campo da sinistra a destra') + f'''
    <rect width="560" height="383" rx="8" fill="#f3f8fa"/>

    {under}

    <g stroke="#9bb6c3" stroke-width="1.25" fill="none">

    <path d="
    M17 16H542V356H17Z
    M279.5 16V356
    M17 85H99.5V287H17
    M542 85H459.5V287H542
    M17 140H44.5V232H17
    M542 140H514.5V232H542
    M17 168H10V204H17
    M542 168H549V204H542
    M99.5 149.4A45.75 45.75 0 0 1 99.5 222.6
    M459.5 149.4A45.75 45.75 0 0 0 459.5 222.6
    "/>

    <circle cx="279.5" cy="186" r="45.75"/>

    <g fill="#9bb6c3">
        <circle cx="279.5" cy="186" r="1.5"/>
        <circle cx="72" cy="186" r="1.5"/>
        <circle cx="487" cy="186" r="1.5"/>
    </g>

    </g>

    {content}

    {label(280, 374, hint + ' ⟶', color, 11)}

    </svg>
    '''


def xy(x, y):

    return (
        17 + x * 5.25,
        356 - y * 3.4
    )


# ============================================================
# HEATMAP
# ============================================================

def density(d, key=None, color=BLUE, dest=False, signed=False):

    if dest:
        a, b = 'end_x', 'end_y'
    else:
        a, b = 'x', 'y'

    valid = (
        d[a].between(0, 100) &
        d[b].between(0, 100)
    )

    if key:
        valid &= d[key].notna()

    z = d.loc[valid]

    if z.empty:
        return None

    weights = (
        z[key].to_numpy(dtype=float)
        if key
        else None
    )

    h = np.histogram2d(
        z[a],
        z[b],
        bins=(18, 12),
        range=((0, 100), (0, 100)),
        weights=weights
    )[0]

    if not np.abs(h).any():
        return None

    xx = np.arange(18)
    yy = np.arange(12)

    gx = np.exp(
        -0.5 * ((xx[:, None] - xx) / 0.86) ** 2
    )

    gy = np.exp(
        -0.5 * ((yy[:, None] - yy) / 0.86) ** 2
    )

    g = gx @ h @ gy

    return h, g, key, color, signed


def heat(d, key=None, color=BLUE, dest=False, signed=False):

    data = density(
        d,
        key=key,
        color=color,
        dest=dest,
        signed=signed
    )

    return draw_heat(data)


def draw_heat(data, peak=None):

    if data is None:
        return EMPTY

    h, g, key, color, signed = data

    maximum = peak or np.abs(g).max()

    if maximum <= 0:
        return EMPTY

    g = g / maximum

    fills = ''

    for i, j in zip(*np.where(np.abs(g) > 0.008)):

        v = g[i, j]

        fill_color = RED if v < 0 else color

        fills += (
            f'<rect x="{17+i*525/18:.1f}" '
            f'y="{16+(11-j)*340/12:.1f}" '
            'width="29.7" height="28.9" '
            f'fill="{fill_color}" '
            f'opacity="{abs(v)**0.65:.2f}"/>'
        )

    annotations = ''

    for i in range(3):
        for j in range(3):

            v = h[
                i*6:i*6+6,
                j*4:j*4+4
            ].sum()

            if abs(v) < 1e-7:
                continue

            x = 104.5 + i * 175
            y = 302 - j * 113.33

            text = fmt(
                v,
                2 if key else 0,
                signed
            )

            annotations += (
                f'<rect x="{x-33}" y="{y-15}" '
                'width="66" height="24" rx="12" '
                'fill="white" opacity=".86"/>'
            )

            annotations += label(
                x,
                y + 2,
                text,
                NAVY,
                13
            )

    background = (
        '<g style="filter:blur(8px)">'
        + fills
        + '</g>'
    )

    return (
        surface(
            annotations,
            background,
            color=color
        )
        + legend(
            (color, 'Positivo' if signed else 'Più intenso'),
            *([(RED, 'Negativo')] if signed else []),
            (SLATE, 'Totali per zona')
        )
    )


# ============================================================
# EVENTI E MARCATORI
# ============================================================

# Stima dai soli eventi sul pallone. Il feed non espone ogni contatto fisico.
TOUCH_TYPES = (1, 2, 3, 7, 8, 10, 11, 12, 13, 14, 15, 16, 41, 49, 50, 52, 54, 59, 61)


def touch_events(events):
    on_ball = events.type_id.isin(TOUCH_TYPES)
    won_header = events.type_id.eq(44) & events.outcome.eq(1)
    valid = events.x.between(0, 100) & events.y.between(0, 100)
    return events.loc[(on_ball | won_header) & valid, ['x', 'y']]


def touch_panels(season, appearances, p, selected):
    """Una lettura mirata del Parquet, senza caricare le altre mappe del profilo."""
    filters = [
        [('player_id', '=', pid),
         ('match_id', 'in', appearances.loc[appearances.player_id.eq(pid), 'match_id'].unique().tolist())]
        for pid in selected
    ]
    events = pd.read_parquet(
        DATA / season / 'campo.parquet',
        columns=['player_id', 'type_id', 'outcome', 'x', 'y'],
        filters=filters,
    )
    maps = [density(touch_events(events[events.player_id.eq(pid)])) for pid in selected]
    peak = max((data[1].max() for data in maps if data is not None), default=0)
    panels = []
    for pid, data in zip(selected, maps):
        total = int(data[0].sum()) if data is not None else 0
        heading = 'Heatmap dei tocchi'
        if len(selected) > 1:
            heading += ' · ' + p.at[pid, 'name']
        panels.append(panel(heading, f'{fmt(total, 0)} azioni sul pallone', draw_heat(data, peak)))
    return panels


def sample(d, limit):

    if len(d) <= limit:
        return d

    indexes = np.linspace(
        0,
        len(d) - 1,
        limit,
        dtype=int
    )

    return d.iloc[indexes]


def limit_note(z, limit):

    if len(z) <= limit:
        return ''

    return (
        f'<small>Mostrati {limit} di {len(z)} eventi '
        'con coordinate, distribuiti nel periodo. '
        'Totali su tutti gli eventi.</small>'
    )


def marks(d, success='ok', c=BLUE):

    z = d.dropna(subset=['x', 'y'])

    if z.empty:
        return EMPTY

    s = ''

    for r in sample(z, 700).itertuples():

        x, y = xy(r.x, r.y)

        ok = (
            True
            if not success
            else bool(getattr(r, success))
        )

        color = c if ok else RED
        fill = color if ok else 'white'

        s += (
            f'<circle cx="{x:.1f}" cy="{y:.1f}" '
            'r="4.3" '
            f'stroke="{color}" '
            f'fill="{fill}" '
            'fill-opacity=".72">'
            f'<title>{e(r.player_name)} · {r.minute}′</title>'
            '</circle>'
        )

    return (
        surface(s, color=c)
        + legend(
            (c, 'Riuscito' if success else 'Evento'),
            *([(RED, 'Fallito')] if success else [])
        )
        + limit_note(z, 700)
    )


# ============================================================
# FRECCE PASSAGGI E CONDUZIONI
# ============================================================

def arrows(d, carry=False, c=BLUE):

    cols = (
        ['cx', 'cy', 'x', 'y']
        if carry
        else ['x', 'y', 'end_x', 'end_y']
    )

    z = d.dropna(subset=cols)

    if z.empty:
        return EMPTY

    s = ''

    limit = (
        max(850, len(z))
        if z.match_id.nunique() == 1
        else 320
    )

    for r in sample(z, limit).itertuples():

        a, b, u, v = [
            getattr(r, k)
            for k in cols
        ]

        x, y = xy(a, b)
        X, Y = xy(u, v)

        angle = math.degrees(
            math.atan2(Y - y, X - x)
        )

        good = carry or bool(r.ok)

        color = c if good else RED

        opacity = (
            0.53
            if len(z) > 110
            else 0.82
        )

        dash = (
            'stroke-dasharray="4 3"'
            if not good
            else ''
        )

        xt_value = (
            r.carry_xt
            if carry
            else r.xt
        )

        s += (
            f'<g opacity="{opacity}" fill="{color}">'
            f'<title>{e(r.player_name)} · '
            f'{r.minute}′ · '
            f'{fmt(xt_value, 3)} xT</title>'
            f'<path d="M{x:.1f} {y:.1f}L{X:.1f} {Y:.1f}" '
            f'stroke="{color}" '
            f'stroke-width="1.4" {dash}/>'
            f'<path d="M0 0L-7 -3L-7 3Z" '
            f'transform="translate({X:.1f} {Y:.1f}) '
            f'rotate({angle:.1f})"/>'
            '</g>'
        )

    return (
        surface(s, color=c)
        + legend(
            (
                c,
                'Conduzione stimata'
                if carry
                else 'Riuscito'
            ),
            *([(RED, 'Fallito')] if not carry else [])
        )
        + limit_note(z, limit)
    )


# ============================================================
# PORTA E PSXG
# ============================================================

def goal(d, keeper=False):

    z = (
        d[d.psxg.notna()]
        .sort_values(
            'psxg',
            ascending=False
        )
    )

    if z.empty:
        return EMPTY

    s = (
        svg(
            'Posizioni nello specchio della porta',
            560,
            231
        )
        + '<rect width="560" height="231" '
        'rx="8" fill="#f3f8fa"/>'
    )

    for i in range(31):

        x = 31 + 16.6 * i

        s += (
            f'<path d="M{x:.1f} 22V188" '
            'stroke="#d8e6eb"/>'
        )

    for i in range(11):

        y = 22 + 16.6 * i

        s += (
            f'<path d="M31 {y:.1f}H529" '
            'stroke="#d8e6eb"/>'
        )

    s += (
        '<path d="M31 188V22H529V188" '
        'fill="none" stroke="#5d7b8b" '
        'stroke-width="5"/>'
        '<path d="M12 188H548" '
        'stroke="#9ab2bc" stroke-width="2"/>'
    )

    targets = []

    for r in z.itertuples():

        x = 31 + 498 * min(
            1,
            max(0, (r.gy - 45) / 10)
        )

        y = 188 - 166 * min(
            1,
            max(0, r.gz / 35)
        )

        color = (
            ORANGE
            if r.type_id == 16
            else BLUE
        )

        radius = 4 + 12 * math.sqrt(
            max(0, r.psxg)
        )

        s += (
            f'<circle cx="{x:.1f}" cy="{y:.1f}" '
            f'r="{radius:.1f}" '
            f'fill="{color}" '
            'fill-opacity=".58" '
            f'stroke="{color}" '
            'stroke-width="1.7"/>'
        )

        targets.append(
            shot_tip(
                r,
                x,
                y,
                radius,
                560,
                231
            )
        )

    s += ''.join(targets)

    s += label(
        280,
        215,
        f'{len(z)} tiri valutati · '
        f'{fmt(z.psxg.sum())} PSxG · '
        f'{z.type_id.eq(16).sum()} gol',
        NAVY,
        14
    )

    return (
        s
        + '</svg>'
        + legend(
            (BLUE, 'Parata'),
            (
                ORANGE,
                'Gol subito'
                if keeper
                else 'Gol'
            ),
            (SLATE, 'Dimensione per PSxG')
        )
    )


# ============================================================
# FILTRI FORMAZIONE
# ============================================================

def select_lineup(z, roster, mode):

    if mode == LINEUPS[0]:
        return z

    if mode == LINEUPS[2]:
        return z[z.before_sub]

    starters = roster[
        roster.is_starter
    ]

    ids = pd.MultiIndex.from_frame(
        starters[
            ['match_id', 'team_id', 'player_id']
        ]
    )

    def started(col):

        index = pd.MultiIndex.from_frame(
            z[
                ['match_id', 'team_id', col]
            ]
        )

        return index.isin(ids)

    return z[
        started('player_id')
        & (
            z.receiver.isna()
            | started('receiver')
        )
    ]


def involvement(z):

    a = z[
        z.receiver.notna()
        & z.player_id.notna()
    ]

    return pd.concat(
        [
            a.player_id,
            a.receiver
        ]
    ).value_counts()


# ============================================================
# RETE DEI PASSAGGI
# ============================================================

def network(z, l, pid=None, peak=0):

    a = z[
        z.receiver.notna()
        & z.player_id.notna()
    ]

    if pid is not None:

        a = a[
            a.player_id.eq(pid)
            | a.receiver.eq(pid)
        ]

    if a.empty:
        return EMPTY

    src = a[
        ['player_id', 'x', 'y']
    ]

    dst = a[
        ['receiver', 'end_x', 'end_y']
    ].copy()

    dst.columns = src.columns

    limit = (
        14
        if (
            a.match_id.nunique() > 1
            or a.team_id.nunique() > 1
        )
        else 22
    )

    pos = (
        pd.concat([src, dst])
        .groupby('player_id')
        .agg(
            x=('x', 'mean'),
            y=('y', 'mean'),
            n=('x', 'size')
        )
        .dropna()
        .nlargest(limit, 'n')
    )

    if pos.empty:
        return EMPTY

    sent = a.player_id.value_counts()
    received = a.receiver.value_counts()

    pairs = (
        a.groupby(
            ['player_id', 'receiver']
        )
        .size()
        .sort_values(ascending=False)
    )

    names = (
        l[
            l.match_id.isin(a.match_id)
            & l.team_id.isin(a.team_id)
        ]
        .drop_duplicates('player_id')
        .set_index('player_id')
    )

    peak = max(
        peak,
        pos.n.max()
    )

    radii = {
        i: math.sqrt(
            8**2
            + (24**2 - 8**2) * n / peak
        )
        for i, n in pos.n.items()
    }

    loc = {}
    key = []

    for i, r in pos.iterrows():

        x, y = xy(r.x, r.y)

        radius = radii[i]

        for n in range(600):

            X = min(
                542 - radius,
                max(
                    17 + radius,
                    x + math.cos(n * 2.4)
                    * 6 * math.sqrt(n)
                )
            )

            Y = min(
                356 - radius,
                max(
                    16 + radius,
                    y + math.sin(n * 2.4)
                    * 6 * math.sqrt(n)
                )
            )

            available = all(
                math.hypot(X-u, Y-v)
                > radius + radii[j] + 2
                for j, (u, v) in loc.items()
            )

            if available:
                break

        loc[i] = (X, Y)

    links = ''

    for (i, j), n in pairs.head(32).items():

        if i not in loc or j not in loc:
            continue

        x, y = loc[i]
        u, v = loc[j]

        width = (
            1 + 7 * n / pairs.max()
        )

        links += (
            f'<path d="M{x:.1f} {y:.1f}L{u:.1f} {v:.1f}" '
            f'stroke="{BLUE}" '
            f'stroke-width="{width:.1f}" '
            'opacity=".37">'
            f'<title>{n} passaggi</title>'
            '</path>'
        )

    for i, (x, y) in loc.items():

        r = (
            names.loc[i]
            if i in names.index
            else None
        )

        name = (
            r.player_name
            if r is not None
            else 'N.d.'
        )

        num = (
            str(r.shirt_number).split('.')[0]
            if (
                r is not None
                and pd.notna(r.shirt_number)
            )
            else '·'
        )

        count = int(
            pos.at[i, 'n']
        )

        details = (
            f'{name} · {count} coinvolgimenti · '
            f'{sent.get(i, 0)} effettuati · '
            f'{received.get(i, 0)} ricevuti'
        )

        radius = radii[i]

        size = min(
            15,
            radius * 1.04
        )

        node_color = (
            ORANGE
            if i == pid
            else NAVY
        )

        links += (
            '<g class="pass-node">'
            f'<title>{e(details)}</title>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" '
            f'r="{radius:.3f}" '
            f'fill="{node_color}" '
            'stroke="white" stroke-width="1.7"/>'
            + label(
                x,
                y + size * 0.34,
                num,
                'white',
                size
            )
            + '</g>'
        )

        key.append(
            f'<span title="{e(details)}">'
            f'<b>{e(num)}</b> '
            f'{e(name)} ({count})'
            '</span>'
        )

    note = (
        'Mostrati i 14 più coinvolti. '
        if len(
            set(sent.index)
            | set(received.index)
        ) > limit
        else ''
    )

    return (
        surface(links)
        + '<div class="keys">'
        + ' · '.join(key)
        + '</div>'
        + '<small>'
        'Pallino più grande per chi effettua '
        'e riceve più passaggi con destinatario stimato. '
        'Spessore per volume. '
        + note
        + 'Fino a 32 legami.'
        '</small>'
    )


# ============================================================
# RACE CUMULATIVE
# ============================================================

def race(d, teams, key, ceiling=0):

    if d.empty:
        return EMPTY

    first_half = d.loc[
        d.period_id == 1,
        'minute'
    ]

    first = (
        max(
            45.0,
            float(first_half.max()) + 1
        )
        if not first_half.empty
        else 45.0
    )

    minute = (
        d.minute
        + d.second / 60
        + (d.period_id == 2) * (first - 45)
    )

    end = max(
        first + 45,
        minute.max()
    )

    z = (
        d[
            d[key].notna()
            & d[key].ne(0)
        ]
        .assign(clock=minute)
        .sort_values(
            'clock',
            kind='stable'
        )
    )

    z['total'] = (
        z.groupby('team_id')[key]
        .cumsum()
    )

    low = (
        min(0.0, z.total.min())
        if not z.empty
        else 0.0
    )

    high = (
        max(
            0.1,
            ceiling,
            z.total.max()
        )
        if not z.empty
        else max(0.1, ceiling)
    )

    def X(v):
        return 42 + 488 * v / end

    def Y(v):
        return 188 - 158 * (v-low) / (high-low)

    s = svg(
        'Andamento cumulativo per minuto',
        560,
        227
    )

    for v in np.linspace(low, high, 5):

        s += (
            f'<path d="M42 {Y(v):.1f}H530" '
            'stroke="#dce6eb"/>'
        )

        s += label(
            35,
            Y(v) + 4,
            fmt(v, 2),
            size=10,
            anchor='end'
        )

    for m in [
        0, 15, 30, 45, 60, 75, 90
    ]:

        clock = (
            m
            if m <= 45
            else m + first - 45
        )

        s += label(
            X(clock),
            210,
            f'{m}′',
            size=11
        )

    s += (
        f'<path d="M{X(first):.1f} 20V188" '
        'stroke="#a3bbc5" '
        'stroke-dasharray="4 4"/>'
    )

    s += label(
        X(first),
        14,
        'Intervallo',
        size=10
    )

    legend_items = []

    for (tid, team), color in zip(
        teams,
        [BLUE, ORANGE]
    ):

        events = z[
            z.team_id == tid
        ]

        path = f'M42 {Y(0):.2f}'
        dots = ''

        for r in events.itertuples():

            x = X(r.clock)
            y = Y(r.total)

            path += (
                f'H{x:.2f}V{y:.2f}'
            )

            if (
                key in ('xg', 'xg_npxg')
                or r.type_id == 16
            ):

                radius = (
                    5
                    if r.type_id == 16
                    else 2.8
                )

                dots += (
                    f'<circle cx="{x:.2f}" '
                    f'cy="{y:.2f}" '
                    f'r="{radius}" '
                    f'fill="{color}" stroke="white">'
                    f'<title>{e(r.player_name)} · '
                    f'{r.minute}′ · '
                    f'{fmt(r.total)}</title>'
                    '</circle>'
                )

        s += (
            f'<path d="{path}H530" '
            f'stroke="{color}" '
            'stroke-width="2.5" '
            'fill="none"/>'
            + dots
        )

        legend_items.append(
            (
                color,
                team + ' · '
                + fmt(events[key].sum())
            )
        )

    return (
        s
        + '</svg>'
        + legend(*legend_items)
    )


# ============================================================
# CLASSIFICHE
# ============================================================

def ranks(d, key=None):

    if key:
        s = d.groupby('player_name')[key].sum()
    else:
        s = d.groupby('player_name').size()

    s = (
        s[s.ne(0)]
        .nlargest(8)
    )

    if s.empty:
        return EMPTY

    maximum = s.abs().max()

    result = ''

    for name, value in s.items():

        percentage = (
            100 * abs(value) / maximum
            if maximum
            else 0
        )

        result += (
            '<div class="barline">'
            f'<div class="pname">{e(name)}</div>'
            f'{bar(percentage)}'
            f'<div class="barval">'
            f'{fmt(value, 2 if key else 0)}'
            '</div>'
            '</div>'
        )

    return result


# ============================================================
# FILTRI PASSAGGI
# ============================================================

def pass_filter(
    d,
    pid=None,
    kind='Tutti su azione',
    result='Tutti',
    sender=None,
    receiver=None
):

    z = d[
        d.type_id.eq(1)
        & d[FILTERS[kind]]
    ]

    if pid is not None:

        z = z[
            z.player_id.eq(pid)
            | z.receiver.eq(pid)
        ]

    if sender is not None:
        z = z[z.player_id.eq(sender)]

    if receiver is not None:
        z = z[z.receiver.eq(receiver)]

    if result != 'Tutti':

        z = z[
            z.ok.eq(
                result == 'Riusciti'
            )
        ]

    return z


def passes(
    d,
    l,
    pid=None,
    kind='Tutti su azione',
    result='Tutti',
    sender=None,
    receiver=None,
    *,
    layout=grid,
    make=panel,
    heat=heat,
    peak=0
):

    z = pass_filter(
        d,
        pid,
        kind,
        result,
        sender,
        receiver
    )

    own = (
        z
        if pid is None
        else z[z.player_id.eq(pid)]
    )

    b = (
        z[z.receiver.eq(pid)]
        if pid is not None
        else z
    )

    out = layout(
        make(
            'Mappa dei passaggi',
            f'{len(own)} tentati · '
            f'{own.ok.sum()} riusciti',
            arrows(own)
        ),
        make(
            'Rete dei passaggi',
            'Legami con ricezione attribuita',
            network(
                z,
                l,
                pid,
                peak
            )
        )
    )

    out += layout(
        make(
            'Origine',
            'Numero di passaggi',
            heat(own)
        ),
        make(
            'Destinazione',
            'Passaggi completati',
            heat(
                own[own.ok],
                dest=True
            )
        )
    )

    if pid is not None:

        out += layout(
            make(
                'Passaggi ricevuti',
                f'{len(b)} collegamenti stimati',
                arrows(b, c=TEAL)
            ),
            make(
                'Da chi riceve',
                'Passaggi',
                ranks(b)
            )
        )

    else:

        out += layout(
            make(
                'Volume per giocatore',
                'Passaggi completati',
                ranks(own[own.ok])
            ),
            make(
                'Creazione',
                'xT positivo generato',
                ranks(own, 'xplus')
            )
        )

    return out


# ============================================================
# ATTACCO
# ============================================================

def attack(z, *, layout=grid, make=panel, heat=heat):

    shots = z[
        z.shot & ~z.own
    ]

    contexts = {
        'open_play': 'Azione',
        'fastbreak': 'Contropiede',
        'indirect_fk': 'Punizione indiretta',
        'corner': 'Corner',
        'throw_in': 'Rimessa',
        'direct_fk': 'Punizione diretta',
        'penalty': 'Rigore'
    }

    rows = []

    for k, g in shots.groupby('context'):

        rows.append([
            e(contexts.get(k, k)),
            len(g),
            g.type_id.eq(16).sum(),
            fmt(g.xg.sum()),
            fmt(g.xg_npxg.sum()),
            fmt(g.psxg.sum(min_count=1))
        ])

    return layout(
        make(
            'Mappa dei tiri',
            shot_summary(shots),
            pitch(shots) if len(shots) else EMPTY
        ),
        make(
            'Porta · PSxG',
            'Vista del tiratore · rigori esclusi',
            goal(shots)
        ),
        make(
            'xG per zona',
            'Tutti i tiri',
            heat(shots, 'xg')
        ),
        make(
            'npxG per zona',
            'Rigori esclusi',
            heat(
                shots[~shots.penalty],
                'xg'
            )
        ),
        make(
            'Contesto del tiro',
            'Totali',
            table(
                [
                    'Situazione',
                    'Tiri',
                    'Gol',
                    'xG',
                    'npxG',
                    'PSxG'
                ],
                rows
            )
        )
    )


# ============================================================
# VALORE E BUILDUP
# ============================================================

def value(z, *, layout=grid, make=panel, heat=heat):

    return layout(
        make(
            'xT positivo',
            'Origine dei passaggi',
            heat(z, 'xplus')
        ),
        make(
            'VAEP netto',
            'Valore per zona',
            heat(
                z,
                'vaep',
                signed=True
            )
        ),
        make(
            'xG Buildup',
            'Dove nasce il contributo',
            heat(
                z[z.build],
                'buildup',
                TEAL
            )
        ),
        make(
            'Passaggi di Buildup',
            'Partecipazione prima dell’ultimo passaggio',
            arrows(
                z[z.build & z.open_pass],
                c=TEAL
            )
        ),
        make(
            'xT netto',
            'Inclusi gli errori',
            heat(
                z,
                'xt',
                signed=True
            )
        ),
        make(
            'Passaggi chiave',
            f'{fmt(z.xa.sum())} xA su tiro',
            arrows(z[z.keypass])
        ),
        make(
            'xT positivo ricevuto',
            'Destinazione dei passaggi riusciti',
            heat(
                z[z.open_pass & z.ok],
                'xplus',
                dest=True
            )
        ),
        make(
            'xT da conduzioni',
            'Valore netto stimato al termine del movimento',
            heat(
                z,
                'carry_xt',
                signed=True
            )
        )
    )


# ============================================================
# DRIBBLING E CONDUZIONI
# ============================================================

def moves(z, *, layout=grid, make=panel, heat=heat):

    a = z[z.dribble]
    b = z[z.cx.notna()]

    return layout(
        make(
            'Dribbling',
            f'{a.ok.sum()} riusciti su {len(a)}',
            marks(a)
        ),
        make(
            'Dove si punta l’uomo',
            'Tentativi per zona',
            heat(a)
        ),
        make(
            'Conduzioni stimate',
            f'{len(b)} movimenti · '
            f'{b.carry_prog.sum()} progressivi',
            arrows(
                b,
                True,
                TEAL
            )
        ),
        make(
            'Ingressi in area',
            'Conduzioni stimate',
            arrows(
                b[b.carry_box],
                True,
                TEAL
            )
        ),
        make(
            'Ingressi in area',
            'Tramite passaggio',
            arrows(z[z.into_box])
        ),
        make(
            'Cross e scarichi',
            'Su azione',
            arrows(
                z[
                    z.open_pass
                    & (z.cross | z.cutback)
                ]
            )
        ),
        make(
            'Origine delle conduzioni',
            'Movimenti stimati',
            heat(
                b.assign(
                    x=b.cx,
                    y=b.cy
                ),
                color=TEAL
            )
        ),
        make(
            'Conduzioni progressive',
            'Movimenti stimati',
            arrows(
                b[b.carry_prog],
                True,
                TEAL
            )
        )
    )


# ============================================================
# DIFESA
# ============================================================

def defence(z, *, layout=grid, make=panel, heat=heat):

    a = z[z.defence]
    b = z[z.type_id.eq(49)]

    return layout(
        make(
            'Azioni difensive',
            f'{len(a)} interventi',
            heat(
                a,
                color=ORANGE
            )
        ),
        make(
            'Recuperi',
            f'{len(b)} totali · '
            f'{b.x.ge(60).sum()} alti',
            marks(
                b,
                None,
                TEAL
            )
        ),
        make(
            'Duelli a terra',
            'Contrasti e tentativi falliti',
            marks(
                z[z.duel].assign(
                    ok=lambda g:
                    g.type_id.eq(7) & g.ok
                )
            )
        ),
        make(
            'Duelli aerei',
            'Tutte le zone',
            marks(
                z[z.type_id.eq(44)]
            )
        ),
        make(
            'Intercetti',
            'Palla intercettata',
            marks(
                z[z.type_id.eq(8)],
                None,
                ORANGE
            )
        ),
        make(
            'Falli commessi',
            'Posizione del fallo',
            marks(
                z[
                    z.type_id.eq(4)
                    & ~z.ok
                ],
                None,
                RED
            )
        ),
        make(
            'Tiri bloccati',
            'Interventi attribuiti',
            marks(
                z[z.block_xg.notna()],
                None,
                ORANGE
            )
        ),
        make(
            'xG ribattuti',
            'Valore dei tiri bloccati',
            heat(
                z,
                'block_xg',
                ORANGE
            )
        )
    )


# ============================================================
# TRANSIZIONI
# ============================================================

def transition(z, *, layout=grid, make=panel, heat=heat):

    high = z[
        z.type_id.eq(49)
        & z.x.ge(60)
    ]

    b = z[z.build_seq]
    a = z[z.high_loss]

    fast = z[
        z.context.eq('fastbreak')
    ]

    return layout(
        make(
            'Recuperi alti',
            f'{fmt(high.after_xg.sum())} xG '
            'nei 15 s successivi nella stessa sequenza',
            marks(
                high,
                None,
                TEAL
            )
        ),
        make(
            'Perdite alte',
            f'{a.react6.sum()} reazioni entro 6 s '
            f'su {len(a)} perdite',
            marks(
                a,
                'react6'
            )
        ),
        make(
            'Inizi di costruzione',
            f'{len(b)} sequenze da 5+ passaggi · '
            f'{b.build_exit.sum()} arrivate '
            'nel terzo finale',
            heat(b)
        ),
        make(
            'Tiri in contropiede',
            'Esito positivo = gol',
            marks(
                fast.assign(
                    ok=lambda q:
                    q.type_id.eq(16)
                )
            )
        ),
        make(
            'Minaccia dopo recupero',
            'xG entro 15 s per zona di recupero',
            heat(
                z,
                'after_xg',
                TEAL
            )
        ),
        make(
            'Costruzioni con tiro',
            f'{b.build_shot.sum()} '
            f'su {len(b)} sequenze',
            marks(
                b,
                'build_shot',
                TEAL
            )
        )
    )


# ============================================================
# PIAZZATI
# ============================================================

def deadballs(z, *, layout=grid, make=panel, heat=heat):

    result = []

    for k in [
        'Corner',
        'Punizione',
        'Rimessa',
        'Rinvio'
    ]:

        a = z[z.dead.eq(k)]

        in_box = (
            a.end_x.ge(84.2857)
            & (a.end_y - 50).abs().le(29.65)
        )

        info = (
            f'{len(a)} battute · '
            f'{in_box.sum()} in area · '
            f'{int(a.restart_shots.sum())} tiri · '
            f'{fmt(a.restart_xg.sum())} xG'
        )

        rows = []

        for side, g in [
            ('Sinistra', a[a.y >= 50]),
            ('Destra', a[a.y < 50])
        ]:

            rows.append([
                side,
                len(g),
                int(g.ok.sum()),
                int(g.restart_shots.sum()),
                fmt(g.restart_xg.sum())
            ])

        result.append(
            make(
                k,
                info,
                heat(a, dest=True)
                + table(
                    [
                        'Lato',
                        'N',
                        'Riuscite',
                        'Tiri',
                        'xG'
                    ],
                    rows
                )
            )
        )

        takers = (
            a.groupby('player_name')
            .agg(
                n=('type_id', 'size'),
                tiri=('restart_shots', 'sum'),
                valore=('restart_xg', 'sum')
            )
            .nlargest(5, 'n')
        )

        rows = []

        for name, v in takers.iterrows():

            rows.append([
                e(name),
                int(v.n),
                int(v.tiri),
                fmt(v.valore)
            ])

        takers_table = (
            table(
                [
                    'Battitore',
                    'N',
                    'Tiri',
                    'xG'
                ],
                rows
            )
            if rows
            else ''
        )

        result.append(
            make(
                k + ' · traiettorie',
                'Dalla battuta al primo arrivo',
                arrows(a) + takers_table
            )
        )

    note = (
        '<small>Tiri e xG entro 30 secondi '
        'nella sequenza della battuta. '
        'Le punizioni dirette sono nella '
        'mappa dei tiri.</small>'
    )

    output = layout(*result)

    if layout is grid:
        return output + note

    return output


# ============================================================
# PORTIERI
# ============================================================

def keeper(d, pid, r, pc, unit):

    a = d[
        d.keeper.eq(pid)
        & d.sot
    ]

    own = d[
        d.player_id.eq(pid)
    ]

    metrics = [
        'saves',
        'save_pct',
        'faced_xg',
        'faced_npxg',
        'faced_ps',
        'prevented'
    ]

    values = []

    for k in metrics:

        percentile = (
            'P' + fmt(pc[k], 0)
            if pd.notna(pc[k])
            else '—'
        )

        values.append(
            (
                LABELS[k],
                fmt(r[k]),
                percentile
            )
        )

    out = kpis(values)

    out += grid(
        panel(
            'Tiri nello specchio affrontati',
            shot_summary(a),
            pitch(a) if len(a) else EMPTY
        ),
        panel(
            'Porta difesa',
            'Vista del tiratore · PSxG senza rigori',
            goal(a, True)
        ),
        panel(
            'Distribuzione dal fondo',
            'Rinvii',
            arrows(
                own[own.launch]
            )
        ),
        panel(
            'Uscite e prese',
            'Prese alte, pugni e interventi da libero',
            marks(
                own[
                    own.type_id.isin(
                        [11, 41, 59]
                    )
                ],
                None,
                TEAL
            )
        )
    )

    note = (
        '<div class="note">'
        'GPV v0.2 non disponibile · '
        'Servono le posizioni simultanee '
        'di portiere e difensori al tiro '
        'e i riferimenti di addestramento. '
        'I gol evitati misurano il rendimento '
        'sulle conclusioni con PSxG valido.'
        '</div>'
    )

    return out + note


# ============================================================
# SEZIONI
# ============================================================

SECTIONS = {
    'Valore e Buildup': value,
    'Tiri e porta': attack,
    'Dribbling e conduzioni': moves,
    'Difesa': defence,
    'Transizioni': transition,
    'Piazzati': deadballs
}


# ============================================================
# RACE PARTITA
# ============================================================

def races(d, teams):

    high = (
        d.groupby('team_id')
        .xg.sum()
        .max()
    )

    pair = (
        '<div class="match-pair">'
        + panel(
            'xG race',
            'Tutti i tiri',
            race(
                d,
                teams,
                'xg',
                high
            )
        )
        + panel(
            'npxG race',
            'Rigori esclusi · stessa scala',
            race(
                d,
                teams,
                'xg_npxg',
                high
            )
        )
        + '</div>'
    )

    indicators = [
        ('xplus', 'xT+ race'),
        ('psxg', 'PSxG race'),
        ('vaep', 'VAEP netto'),
        ('xt', 'xT netto'),
        ('buildup', 'xG Buildup')
    ]

    panels = []

    for k, title in indicators:

        panels.append(
            panel(
                title,
                'Cumulata per minuto',
                race(d, teams, k)
            )
        )

    return pair + grid(*panels)


# ============================================================
# CONFRONTO CON LA LEGA
# ============================================================

def comparison(g, t, d, tid):

    t = with_npxga(t)

    g = t[
        t.team_id.eq(tid)
        & t.match_id.isin(g.match_id)
    ]

    keys = {
        'points': 'Punti',
        'xp': 'Punti attesi',
        'xg': 'xG',
        'xg_npxg': 'npxG',
        'xga': 'xG concessi',
        'npxga': 'npxG concessi',
        'xgd': 'Differenza xG',
        'psxg': 'PSxG',
        'shots': 'Tiri',
        'prog_ok': 'Progressivi riusciti',
        'entries': 'Ingressi su passaggio',
        'field_tilt': 'Field tilt %',
        'ppda': 'PPDA',
        'bdp': 'BDP %',
        'high_recoveries': 'Recuperi alti',
        'xt_positive': 'xT positivo',
        'vaep': 'VAEP',
        'build_seq': 'Costruzioni da 5+ passaggi'
    }

    league = (
        t.groupby('team_id')[list(keys)]
        .mean()
    )

    avg = g[list(keys)].mean()

    rows = []

    for k, name in keys.items():

        vals = league[k].dropna()

        if vals.empty or pd.isna(avg[k]):
            continue

        minimum = vals.min()
        maximum = vals.max()

        def pos(x):

            if maximum > minimum:
                return (
                    6
                    + 88 * (x-minimum)
                    / (maximum-minimum)
                )

            return 50

        pts = ''

        for v in vals:

            pts += (
                f'<i style="left:{pos(v):.1f}%" '
                f'title="{fmt(v)}"></i>'
            )

        strip = (
            f'<div class="strip">{pts}'
            f'<em style="left:{pos(avg[k]):.1f}%"></em>'
            '</div>'
        )

        rows.append([
            name,
            fmt(avg[k]),
            strip,
            fmt(vals.mean())
        ])

    first = panel(
        'Confronto con la lega',
        'Medie per gara · dal minimo al massimo',
        table(
            [
                'Indicatore',
                'Club',
                'Distribuzione',
                'Lega'
            ],
            rows,
            points=(1,)
        )
    )

    subsets = [
        g[g.home],
        g[~g.home]
    ]

    rows = []

    for k, label0 in keys.items():

        rows.append([
            label0,
            *[
                fmt(v[k].mean())
                for v in subsets
            ]
        ])

    split = panel(
        'Casa e trasferta',
        'Medie per gara',
        table(
            [
                'Indicatore',
                'Casa',
                'Fuori'
            ],
            rows
        )
    )

    z = d[
        d.team_id == tid
    ]

    opp = d[
        d.team_id != tid
    ]

    indicators = [
        ('xg', 'xG'),
        ('xg_npxg', 'npxG'),
        ('psxg', 'PSxG'),
        ('xplus', 'xT+'),
        ('vaep', 'VAEP'),
        ('sot', 'In porta'),
        ('prog', 'Progressivi tentati'),
        ('dribble', 'Dribbling')
    ]

    rows = []

    for k, name in indicators:

        values = []

        for df in (z, opp):
            for half in (1, 2):

                values.append(
                    fmt(
                        df.loc[
                            df.period_id == half,
                            k
                        ].sum()
                    )
                )

        rows.append([
            name,
            *values
        ])

    halves = panel(
        'Primo e secondo tempo',
        'Totali del periodo',
        table(
            [
                'Indicatore',
                '1°',
                '2°',
                'Avv. 1°',
                'Avv. 2°'
            ],
            rows
        )
    )

    shape_rows = []

    grouped = sorted(
        g.groupby('shape_start'),
        key=lambda x: -len(x[1])
    )

    for name, a in grouped:

        shape_rows.append([
            e(name),
            len(a),
            a.points.sum(),
            fmt(a.xg.sum()),
            fmt(a.xg_npxg.sum()),
            fmt(a.xga.sum()),
            fmt(a.npxga.sum())
        ])

    shape = panel(
        'Assetti iniziali',
        'Stima dai ruoli dei titolari',
        table(
            [
                'Modulo',
                'Gare',
                'Pt',
                'xG',
                'npxG',
                'xGA',
                'npxGA'
            ],
            shape_rows
        )
    )

    efficiencies = []

    for name, q in [
        ('A favore', z),
        ('Avversari', opp)
    ]:

        build = q[q.build_seq]

        high = q[
            q.type_id.eq(49)
            & q.x.ge(60)
        ]

        fast = q[
            q.context.eq('fastbreak')
        ]

        loss = q[q.high_loss]

        groups = [
            (
                'Costruzioni al terzo finale',
                build,
                build.build_exit
            ),
            (
                'Costruzioni al tiro',
                build,
                build.build_shot
            ),
            (
                'Recuperi alti con tiro entro 15 s',
                high,
                high.after_xg.gt(0)
            ),
            (
                'Reazione entro 6 s',
                loss,
                loss.react6
            ),
            (
                'Tiri in contropiede in gol',
                fast,
                fast.type_id.eq(16)
            )
        ]

        rows = []

        for title, part, success in groups:

            percentage = (
                100 * success.mean()
                if len(part)
                else 0
            )

            rows.append([
                title,
                len(part),
                int(success.sum()),
                fmt(percentage, 1)
            ])

        efficiencies.append(
            panel(
                name,
                'Esiti e transizioni',
                table(
                    [
                        'Sequenze',
                        'N',
                        'Esiti',
                        '%'
                    ],
                    rows
                )
            )
        )

    return grid(
        first,
        split,
        halves,
        shape,
        *efficiencies
    )


# ============================================================
# ROSA
# ============================================================

def roster(l, minimum=270):

    p = players(l, True)

    p = p[
        p.minutes.ge(minimum)
    ]

    if p.empty:
        return EMPTY

    sections = {
        'Attacco': (
            'np_goals xg xg_npxg np_shots '
            'np_quality psxg xg_fast xg_set'
        ),
        'Creatività': (
            'assists xa keypasses xa_cross '
            'xt_positive carry_plus takeons buildup'
        ),
        'Passaggi': (
            'passes accuracy long_share cross_pct '
            'prog_ok carry_progress box_pass'
        ),
        'Difesa': (
            'duels aerial_wins interceptions clearance '
            'recoveries tackle_won def_events'
        )
    }

    out = ''

    for title, keys in sections.items():

        cols = keys.split()

        percentile_ranks = (
            p[cols].rank(pct=True)
        )

        rows = []

        for i, r in p.iterrows():

            cells = []

            for k in cols:

                if pd.notna(r[k]):

                    intensity = (
                        0.38
                        * percentile_ranks.at[i, k]
                    )

                    cells.append(
                        '<span class="tint" '
                        'style="background:'
                        f'rgba(22,147,197,{intensity:.2f})">'
                        f'{fmt(r[k])}'
                        '</span>'
                    )

                else:
                    cells.append('—')

            rows.append([
                e(r['name']),
                int(r.minutes),
                *cells
            ])

        headers = [
            'Giocatore',
            'Min',
            *[
                e(LABELS[k])
                for k in cols
            ]
        ]

        out += panel(
            title,
            'Per 90 minuti · intensità relativa alla rosa',
            table(
                headers,
                rows
            )
        )

    return out


# ============================================================
# REPORT COMPLETO CLUB
# ============================================================

def complete(
    t,
    team,
    l,
    shots,
    d,
    average=False,
    lineup=LINEUPS[0]
):

    import report as ui

    g = t[
        t.team.eq(team)
    ]

    if g.empty:
        return EMPTY

    tid = g.team_id.iat[0]

    club = l[
        l.team.eq(team)
    ]

    p = players(
        club,
        False
    )

    z = d[
        d.team_id.eq(tid)
    ]

    opp = d[
        ~d.team_id.eq(tid)
    ]

    body = ui.squad(
        t,
        team,
        p,
        shots,
        short=True,
        average=average
    )

    passing = select_lineup(
        z,
        club,
        lineup
    )

    sections = [
        (
            'Rendimento',
            comparison(
                g,
                t,
                d,
                tid
            )
        ),
        (
            'Passaggi · ' + lineup,
            passes(
                passing,
                club
            )
        )
    ]

    for shape, m in g.groupby('shape_start'):

        sel = passing[
            passing.match_id.isin(m.match_id)
            & passing.open_pass
        ]

        section = grid(
            panel(
                'Assetto iniziale',
                f'{len(m)} gare · {lineup}',
                network(
                    sel,
                    club
                )
            ),
            panel(
                'Progressivi riusciti',
                'Passaggi',
                ranks(
                    sel[
                        sel.prog
                        & sel.ok
                    ]
                )
            )
        )

        sections.append(
            (
                'Rete · ' + str(shape),
                section
            )
        )

    for title, fn in SECTIONS.items():

        sections.append(
            (
                title,
                fn(z)
            )
        )

    concessions = (
        grid(
            panel(
                'xT+ concesso',
                'Avversari',
                heat(
                    opp,
                    'xplus',
                    ORANGE
                )
            ),
            panel(
                'Dribbling affrontati',
                'Avversari',
                heat(
                    opp[opp.dribble],
                    color=ORANGE
                )
            )
        )
        + attack(opp)
        + transition(opp)
    )

    sections.extend([
        (
            'Concessioni',
            concessions
        ),
        (
            'Piazzati subiti',
            deadballs(opp)
        ),
        (
            'Rosa',
            roster(
                club,
                0
            )
        ),
        (
            'Indicatori tattici',
            ui.tactical(
                g.mean(numeric_only=True),
                t.mean(numeric_only=True),
                'Lega'
            )
        )
    ])

    nav = '<div class="chapters">'

    for i, (name, _) in enumerate(sections):

        nav += (
            f'<a href="#cap{i}">'
            f'{e(name)}'
            '</a>'
        )

    nav += '</div>'

    content = ''

    for i, (name, section_content) in enumerate(sections):

        heading = ui.title(
            name,
            team,
            f'{i+1:02d} · Saudi Pro League'
        )

        content += (
            f'<section class="chapter" id="cap{i}">'
            + heading
            + section_content
            + '</section>'
        )

    return nav + body + content
