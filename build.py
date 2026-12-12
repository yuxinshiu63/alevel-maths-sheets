#!/usr/bin/env python3
"""Generate printable A-Level Maths Formula & Revision Cheat-Sheet site from edu-demo verified JSONs.
Read-only against /Users/anshuman/edu-demo/ — never modifies edu-demo files.
"""
import glob
import html
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / 'docs'
TOPICS_DIR = DOCS / 'topics'
EDU_LESSONS = Path('/Users/anshuman/edu-demo/lessons')
EDU_PKGS = Path('/Users/anshuman/edu-demo/tmp/upload/pkgs')
SITE_URL = 'https://yuxinshiu63.github.io/alevel-maths-sheets'
SITE_TITLE = 'A-Level Maths Cheat Sheets'
INDEXNOW_KEY = '7c4e9f2a81d64b35a0f29e6d1c84b3a7'

SKIP_FILES = {'thumbs.json', 'first-principles.json'}

STRANDS = [
    ('Algebra & Functions', [
        'simultaneous-equations',
        'factor-theorem',
        'partial-fractions',
        'composite-inverse-functions',
        'graph-transformations',
        'logarithms',
        'binomial-expansion',
        'sequences-and-series',
    ]),
    ('Coordinate Geometry & Trigonometry', [
        'circles',
        'trig-identities',
    ]),
    ('Differentiation', [
        'differentiation-first-principles',
        'chain-rule',
        'product-and-quotient-rules',
        'tangents-and-normals',
        'implicit-differentiation',
    ]),
    ('Integration & Differential Equations', [
        'integration-by-substitution',
        'integration-by-parts',
        'integrating-xn-ln-x',
        'checking-integrals',
        'parametric-integration',
        'trapezium-rule',
        'differential-equations',
    ]),
    ('Statistics & Mechanics', [
        'binomial-distribution',
        'hypothesis-testing',
        'suvat-equations',
    ]),
]

SYMBOLS = {
    'pi': 'π',
    'delta': 'δ',
    'infty': '∞',
    'times': '×',
    'cdot': '·',
    'div': '÷',
    'pm': '±',
    'leq': '≤',
    'geq': '≥',
    'neq': '≠',
    'approx': '≈',
    'equiv': '≡',
    'sim': '∼',
    'to': '→',
    'Rightarrow': '⇒',
    'Leftrightarrow': '⇔',
    'dots': '…',
    'circ': '°',
    'quad': '&emsp;',
}

OPERATORS = {'sin', 'cos', 'tan', 'sec', 'csc', 'cot', 'arctan', 'arcsin', 'arccos', 'ln', 'log', 'lim'}
BIG_OPS = {'int': '∫', 'sum': '∑'}


class TexParser:
    """Recursive-descent parser converting the 39 LaTeX constructs in edu-demo to semantic HTML."""

    def __init__(self, s):
        self.s = s
        self.n = len(s)
        self.i = 0

    def parse(self, stop_at=None):
        out = []
        while self.i < self.n:
            ch = self.s[self.i]
            if stop_at and ch == stop_at:
                self.i += 1
                break
            token = self._parse_atom()
            # Attach any following subscripts/superscripts
            sub = None
            sup = None
            while self.i < self.n and self.s[self.i] in ('_', '^'):
                kind = self.s[self.i]
                self.i += 1
                arg = self._parse_script_arg()
                if kind == '_':
                    sub = arg
                else:
                    sup = arg
            if sub is not None or sup is not None:
                if token.startswith('<span class="bigop">') or token == '<span class="op">lim</span>':
                    if sub is not None and sup is not None:
                        out.append(
                            f'<span class="limop">{token}'
                            f'<span class="limstack"><span class="lsup">{sup}</span><span class="lsub">{sub}</span></span></span>'
                        )
                    elif sub is not None:
                        out.append(f'<span class="limop">{token}<sub>{sub}</sub></span>')
                    else:
                        out.append(f'<span class="limop">{token}<sup>{sup}</sup></span>')
                else:
                    out.append(token)
                    if sub is not None:
                        out.append(f'<sub>{sub}</sub>')
                    if sup is not None:
                        out.append(f'<sup>{sup}</sup>')
            else:
                out.append(token)
        return ''.join(out)

    def _skip_ws(self):
        while self.i < self.n and self.s[self.i] == ' ':
            self.i += 1

    def _read_group(self):
        self._skip_ws()
        if self.i >= self.n:
            return ''
        if self.s[self.i] == '{':
            self.i += 1
            return self.parse(stop_at='}')
        return self._parse_atom()

    def _read_raw_group(self):
        self._skip_ws()
        if self.i >= self.n:
            return ''
        if self.s[self.i] == '{':
            self.i += 1
            depth = 1
            start = self.i
            while self.i < self.n and depth > 0:
                if self.s[self.i] == '{':
                    depth += 1
                elif self.s[self.i] == '}':
                    depth -= 1
                self.i += 1
            return self.s[start:self.i - 1]
        ch = self.s[self.i]
        self.i += 1
        return ch

    def _parse_script_arg(self):
        self._skip_ws()
        if self.i >= self.n:
            return ''
        if self.s[self.i] == '{':
            self.i += 1
            return self.parse(stop_at='}')
        return self._parse_atom()

    def _parse_atom(self):
        ch = self.s[self.i]
        if ch == '{':
            self.i += 1
            return self.parse(stop_at='}')
        if ch == '}':
            self.i += 1
            return ''
        if ch == '\\':
            self.i += 1
            if self.i >= self.n:
                return ''
            c = self.s[self.i]
            if c in (',', ';', ' ', ':', '!'):
                self.i += 1
                return '&thinsp;' if c in (',', ';') else ('&nbsp;' if c == ' ' else '')
            if c in ('{', '}', '|', '%'):
                self.i += 1
                return html.escape(c)
            start = self.i
            while self.i < self.n and self.s[self.i].isalpha():
                self.i += 1
            cmd = self.s[start:self.i]
            if cmd in ('frac', 'dfrac'):
                num = self._read_group()
                den = self._read_group()
                return f'<span class="frac"><span class="num">{num}</span><span class="den">{den}</span></span>'
            if cmd == 'binom':
                top = self._read_group()
                bot = self._read_group()
                return (
                    f'<span class="binom"><span class="bpar">(</span>'
                    f'<span class="bstack"><span>{top}</span><span>{bot}</span></span>'
                    f'<span class="bpar">)</span></span>'
                )
            if cmd == 'sqrt':
                self._skip_ws()
                idx_html = ''
                if self.i < self.n and self.s[self.i] == '[':
                    self.i += 1
                    idx_html = f'<sup class="ridx">{self.parse(stop_at="]")}</sup>'
                body = self._read_group()
                return f'{idx_html}<span class="sqrt"><span class="rad">√</span><span class="radicand">{body}</span></span>'
            if cmd == 'text':
                raw = self._read_raw_group()
                return f'<span class="mtext">{html.escape(raw)}</span>'
            if cmd in ('left', 'right'):
                self._skip_ws()
                if self.i < self.n:
                    d = self.s[self.i]
                    if d == '\\':
                        self.i += 1
                        if self.i < self.n:
                            d = self.s[self.i]
                            self.i += 1
                            return html.escape(d)
                    else:
                        self.i += 1
                        if d == '.':
                            return ''
                        return f'<span class="delim">{html.escape(d)}</span>'
                return ''
            if cmd in BIG_OPS:
                return f'<span class="bigop">{BIG_OPS[cmd]}</span>'
            if cmd in OPERATORS:
                return f'<span class="op">{cmd}</span>'
            if cmd in SYMBOLS:
                sym = SYMBOLS[cmd]
                if cmd in ('times', 'cdot', 'div', 'pm', 'leq', 'geq', 'neq', 'approx', 'equiv', 'sim', 'to', 'Rightarrow', 'Leftrightarrow'):
                    return f' {sym} '
                return sym
            raise ValueError(f'Unhandled LaTeX macro: \\{cmd} in {self.s!r}')
        self.i += 1
        if ch == '-':
            return '−'
        if ch in ('=', '+', '<', '>'):
            return f' {html.escape(ch)} '
        if ch == ' ':
            return ' '
        return html.escape(ch)


def tex_to_html(tex):
    if not tex:
        return ''
    return TexParser(str(tex)).parse()


def render_inline(text):
    if not text:
        return ''
    parts = str(text).split('$')
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            out.append(f'<span class="math">{tex_to_html(part)}</span>')
        else:
            out.append(html.escape(part))
    return ''.join(out)


REL_PREFIX = re.compile(r'^\s*(\\approx|\\leq|\\geq|\\neq|\\equiv|\\Rightarrow|\\Leftrightarrow|=|<|>)')


def format_working_line(ln):
    lhs = (ln.get('lhs') or '').strip()
    rhs_list = [str(x).strip() for x in (ln.get('rhs') or []) if str(x).strip()]
    segs = []
    if lhs:
        segs.append(tex_to_html(lhs))
    for idx, r in enumerate(rhs_list):
        if REL_PREFIX.match(r):
            segs.append(tex_to_html(r))
        elif lhs or idx > 0:
            segs.append(' = ' + tex_to_html(r))
        else:
            segs.append(' = ' + tex_to_html(r))
    return ''.join(segs)


def load_youtube_map():
    """Map lesson slug -> {'long': (title, url), 'shorts': [(title, url), ...]} from upload-state.json."""
    by_base = {}
    if not EDU_PKGS.exists():
        return by_base
    for st_path in sorted(EDU_PKGS.glob('*/upload-state.json')):
        st = json.loads(st_path.read_text(encoding='utf-8'))
        vid = st.get('video_id') or st.get('steps', {}).get('insert', {}).get('video_id')
        if not vid:
            continue
        slug = st.get('slug') or st_path.parent.name
        url = f'https://youtu.be/{vid}'
        meta_path = st_path.parent / 'metadata.json'
        title = slug.replace('-', ' ').title()
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding='utf-8'))
            if meta.get('title'):
                title = meta['title']
        if '-short' in slug:
            base = slug.split('-short')[0]
            by_base.setdefault(base, {'long': None, 'shorts': []})['shorts'].append((title, url))
        else:
            by_base.setdefault(slug, {'long': None, 'shorts': []})['long'] = (title, url)
    return by_base


def load_lessons():
    lessons = {}
    for p in sorted(EDU_LESSONS.glob('*.json')):
        if p.name in SKIP_FILES:
            continue
        data = json.loads(p.read_text(encoding='utf-8'))
        if 'scenes' not in data:
            continue
        slug = data.get('meta', {}).get('id') or p.stem
        lessons[slug] = data
    return lessons


def layout_shell(title, desc, canonical, body_html, depth=0, extra_ld=None):
    prefix = '../' * depth
    ld = f'<script type="application/ld+json">{json.dumps(extra_ld, ensure_ascii=False)}</script>' if extra_ld else ''
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary">
<link rel="canonical" href="{canonical}">
<link rel="stylesheet" href="{prefix}style.css">
{ld}
</head>
<body>
<header class="hdr no-print">
  <div class="wrap hdr-in">
    <a class="brand" href="{prefix}index.html">A-Level Maths Cheat Sheets</a>
    <nav class="nav">
      <a href="{prefix}index.html">All 25 Topics</a>
      <a href="{prefix}formulas.html">Master Formula Sheet</a>
    </nav>
  </div>
</header>
<main class="wrap">
{body_html}
</main>
<footer class="foot">
  <div class="wrap">
    <p>Companion printable revision notes for <strong>A-Level Maths, Step by Step</strong> · All worked examples verified symbolically with SymPy · Free for students and teachers to print.</p>
  </div>
</footer>
</body>
</html>
'''


def render_topic_page(slug, data, strand, yt_info, prev_item, next_item):
    meta = data['meta']
    title = meta['title']
    scenes = data['scenes']

    title_scene = next((s for s in scenes if s.get('layout') == 'title'), {})
    subtitle = title_scene.get('subtitle', 'A-level Maths')
    boards = [s for s in scenes if s.get('layout') == 'board']
    workings = [s for s in scenes if s.get('layout') == 'working' and not str(s.get('id', '')).startswith('practice')]
    practices = [s for s in scenes if s.get('layout') == 'working' and str(s.get('id', '')).startswith('practice')]
    mistakes = next((s for s in scenes if s.get('layout') == 'mistakes'), None)
    end_scene = next((s for s in scenes if s.get('layout') == 'end'), {})

    # 1. Key formula & recipe card
    formula_html = ''
    if end_scene.get('formula') or end_scene.get('recipe'):
        f_block = f'<div class="key-formula math">{tex_to_html(end_scene["formula"])}</div>' if end_scene.get('formula') else ''
        r_block = f'<p class="recipe">{render_inline(end_scene["recipe"])}</p>' if end_scene.get('recipe') else ''
        formula_html = f'''
        <section class="key-box">
          <div class="key-label">KEY FORMULA &amp; EXAM RECIPE</div>
          {f_block}
          {r_block}
        </section>'''

    # 2. Method / board cards
    board_parts = []
    for b in boards:
        heading = b.get('heading') or b.get('chapter') or 'The Method'
        items_html = []
        for it in b.get('items', []):
            t = it.get('type')
            if t == 'numbered':
                items_html.append(f'<div class="m-step"><span class="m-num">{it.get("n", "")}</span><span>{render_inline(it.get("text", ""))}</span></div>')
            elif t == 'math':
                items_html.append(f'<div class="m-math math">{tex_to_html(it.get("tex", ""))}</div>')
            elif t == 'note':
                items_html.append(f'<p class="m-note">{render_inline(it.get("text", ""))}</p>')
            elif t == 'subheading':
                items_html.append(f'<h3 class="m-sub">{render_inline(it.get("text", ""))}</h3>')
        board_parts.append(f'<section class="card"><h2>{html.escape(heading)}</h2>{"".join(items_html)}</section>')

    # 3. Worked examples
    ex_parts = []
    for w in workings:
        lbl = w.get('label') or w.get('chapter') or 'Worked Example'
        chap = w.get('chapter') or ''
        q_html = f'<p class="q">{render_inline(w["question"])}</p>' if w.get('question') else ''
        rows = []
        for ln in w.get('lines', []):
            eq = format_working_line(ln)
            cap = render_inline(ln.get('caption') or '')
            cls = 'step-row final' if ln.get('final') else 'step-row'
            indent_cls = ' eq-cont' if not (ln.get('lhs') or '').strip() else ''
            rows.append(
                f'<div class="{cls}"><div class="eq math{indent_cls}">{eq}</div>'
                f'<div class="cap">{cap}</div></div>'
            )
        sub_h = f' <span class="ex-sub">— {html.escape(chap.split(":", 1)[-1].strip())}</span>' if ':' in chap else ''
        ex_parts.append(f'''
        <article class="ex-card">
          <h3>{html.escape(lbl)}{sub_h}</h3>
          {q_html}
          <div class="steps">{"".join(rows)}</div>
        </article>''')

    # 4. Common mistakes
    mistake_html = ''
    if mistakes and mistakes.get('rows'):
        m_cards = []
        for r in mistakes['rows']:
            wn = f'<div class="mnote">{render_inline(r["wrong_note"])}</div>' if r.get('wrong_note') else ''
            rn = f'<div class="mnote">{render_inline(r["right_note"])}</div>' if r.get('right_note') else ''
            m_cards.append(f'''
            <div class="m-pair">
              <div class="m-title">{render_inline(r.get('title', ''))}</div>
              <div class="m-cols">
                <div class="m-wrong"><span class="tag-bad">✗ Common Mistake</span><div class="math">{tex_to_html(r.get('wrong', ''))}</div>{wn}</div>
                <div class="m-right"><span class="tag-ok">✓ Correct Method</span><div class="math">{tex_to_html(r.get('right', ''))}</div>{rn}</div>
              </div>
            </div>''')
        mistake_html = f'<section class="card page-break"><h2>Common Exam Mistakes to Avoid</h2>{"".join(m_cards)}</section>'

    # 5. Your Turn practice question(s) (interactive toggle)
    practice_html = ''
    if practices:
        p_blocks = []
        for idx_p, pr in enumerate(practices):
            plbl = pr.get('label') or (f'Practice {idx_p + 1}' if len(practices) > 1 else 'Your Turn')
            pq = render_inline(pr.get('question', ''))
            p_rows = []
            for ln in pr.get('lines', []):
                eq = format_working_line(ln)
                cap = render_inline(ln.get('caption') or '')
                cls = 'step-row final' if ln.get('final') else 'step-row'
                p_rows.append(f'<div class="{cls}"><div class="eq math">{eq}</div><div class="cap">{cap}</div></div>')
            heading_sub = f'<h3>{html.escape(plbl)}</h3>' if len(practices) > 1 else ''
            p_blocks.append(f'''
            <div class="p-item">
              {heading_sub}
              <p class="q">{pq}</p>
              <details class="sol-toggle">
                <summary>Show / Hide Step-by-Step Verified Solution</summary>
                <div class="steps">{"".join(p_rows)}</div>
              </details>
            </div>''')
        title_p = f'Your Turn — Practice Questions ({len(practices)})' if len(practices) > 1 else 'Your Turn — Practice Question'
        practice_html = f'<section class="card practice-card"><h2>{title_p}</h2>{"".join(p_blocks)}</section>'

    # 6. Companion YouTube Videos
    yt_html = ''
    if yt_info:
        links = []
        if yt_info.get('long'):
            lt, lu = yt_info['long']
            links.append(f'<a class="yt-main" href="{html.escape(lu)}" target="_blank" rel="noopener">▶ Watch Full Lesson: {html.escape(lt)}</a>')
        if yt_info.get('shorts'):
            sh_items = ''.join(
                f'<li><a href="{html.escape(su)}" target="_blank" rel="noopener">⚡ {html.escape(st)}</a></li>'
                for st, su in yt_info['shorts']
            )
            links.append(f'<div class="yt-shorts"><p class="yt-sub">60-Second Worked Example Shorts:</p><ul>{sh_items}</ul></div>')
        yt_html = f'<section class="card yt-card no-print"><h2>Watch the Video Lesson</h2>{"".join(links)}</section>'

    # Prev / Next nav
    nav_links = ['<a href="../index.html">← All 25 Topics</a>']
    if prev_item:
        nav_links.append(f'<a href="{prev_item[0]}.html">← {html.escape(prev_item[1])}</a>')
    if next_item:
        nav_links.append(f'<a href="{next_item[0]}.html">{html.escape(next_item[1])} →</a>')

    body = f'''
    <div class="crumb no-print"><a href="../index.html">Home</a> / <span>{html.escape(strand)}</span> / <strong>{html.escape(title)}</strong></div>
    <div class="topic-head">
      <div>
        <span class="strand-pill">{html.escape(strand)}</span>
        <h1>{html.escape(title)}</h1>
        <p class="sub">{html.escape(subtitle)}</p>
      </div>
      <button type="button" class="print-btn no-print" onclick="window.print()">Print / Save PDF</button>
    </div>
    {formula_html}
    {yt_html}
    {''.join(board_parts)}
    <section class="sec">
      <h2>Worked Examples ({len(workings)} Step-by-Step)</h2>
      {''.join(ex_parts)}
    </section>
    {mistake_html}
    {practice_html}
    <nav class="pager no-print">{' '.join(nav_links)}</nav>
    '''

    ld = {
        '@context': 'https://schema.org',
        '@type': 'LearningResource',
        'name': f'{title} – A-Level Maths Cheat Sheet',
        'educationalLevel': 'A-Level',
        'learningResourceType': 'Study Guide',
        'description': f'Printable A-Level Maths revision sheet for {title}: key formulas, {len(workings)} worked examples, common exam mistakes, and practice question.',
        'isAccessibleForFree': True,
    }
    return layout_shell(
        f'{title} – A-Level Maths Printable Cheat Sheet',
        f'Printable A-Level Maths revision notes for {title}: key formulas, {len(workings)} SymPy-verified worked examples, common exam mistakes, and practice question.',
        f'{SITE_URL}/topics/{slug}.html',
        body,
        depth=1,
        extra_ld=ld,
    )


def render_formulas_page(ordered_topics, lessons):
    sections = []
    for strand, slugs in STRANDS:
        rows = []
        for slug in slugs:
            if slug not in lessons:
                continue
            d = lessons[slug]
            t = d['meta']['title']
            end = next((s for s in d['scenes'] if s.get('layout') == 'end'), {})
            f_html = f'<div class="math f-eq">{tex_to_html(end["formula"])}</div>' if end.get('formula') else ''
            r_html = f'<div class="f-rec">{render_inline(end["recipe"])}</div>' if end.get('recipe') else ''
            rows.append(
                f'<tr><td><a href="topics/{slug}.html"><strong>{html.escape(t)}</strong></a></td>'
                f'<td>{f_html}</td><td>{r_html}</td></tr>'
            )
        sections.append(f'''
        <section class="card f-sec">
          <h2>{html.escape(strand)}</h2>
          <table class="f-tbl">
            <thead><tr><th>Topic</th><th>Key Formula</th><th>Exam Recipe</th></tr></thead>
            <tbody>{''.join(rows)}</tbody>
          </table>
        </section>''')

    body = f'''
    <div class="topic-head">
      <div>
        <span class="strand-pill">COMPLETE REVISION SUMMARY</span>
        <h1>A-Level Maths Master Formula &amp; Exam Recipe Sheet</h1>
        <p class="sub">All {len(ordered_topics)} core topics on one printable reference sheet. Click any topic for worked examples, common exam mistakes, and practice questions.</p>
      </div>
      <button type="button" class="print-btn no-print" onclick="window.print()">Print / Save PDF</button>
    </div>
    {''.join(sections)}
    '''
    return layout_shell(
        'A-Level Maths Master Formula & Recipe Sheet – Free Printable PDF',
        f'All {len(ordered_topics)} essential A-Level Maths formulas and step-by-step exam recipes on one clean printable sheet.',
        f'{SITE_URL}/formulas.html',
        body,
        depth=0,
    )


def render_index(ordered_topics, lessons, yt_map):
    total_examples = sum(
        sum(1 for s in lessons[slug]['scenes'] if s.get('layout') == 'working' and not str(s.get('id', '')).startswith('practice'))
        for slug, _ in ordered_topics
    )
    total_videos = sum(
        (1 if yt_map.get(slug, {}).get('long') else 0) + len(yt_map.get(slug, {}).get('shorts', []))
        for slug, _ in ordered_topics
    )

    strand_blocks = []
    for strand, slugs in STRANDS:
        cards = []
        for slug in slugs:
            if slug not in lessons:
                continue
            d = lessons[slug]
            t = d['meta']['title']
            ts = next((s for s in d['scenes'] if s.get('layout') == 'title'), {})
            end = next((s for s in d['scenes'] if s.get('layout') == 'end'), {})
            n_ex = sum(1 for s in d['scenes'] if s.get('layout') == 'working' and not str(s.get('id', '')).startswith('practice'))
            yt = yt_map.get(slug)
            vcount = (1 if yt and yt.get('long') else 0) + (len(yt['shorts']) if yt else 0)
            vbadge = f'<span class="v-badge">▶ {vcount} video{"s" if vcount != 1 else ""}</span>' if vcount else ''
            f_prev = f'<div class="card-eq math">{tex_to_html(end["formula"])}</div>' if end.get('formula') else ''
            search_key = html.escape((t + ' ' + strand + ' ' + ts.get('subtitle', '')).lower())
            cards.append(f'''
            <a class="t-card" href="topics/{slug}.html" data-search="{search_key}">
              <div class="t-top"><h3>{html.escape(t)}</h3>{vbadge}</div>
              {f_prev}
              <p class="t-meta">{n_ex} worked examples · common mistakes · practice Q</p>
            </a>''')
        strand_blocks.append(f'<section class="strand-sec" data-strand><h2>{html.escape(strand)}</h2><div class="t-grid">{"".join(cards)}</div></section>')

    body = f'''
    <section class="hero">
      <p class="eyebrow">FREE PRINTABLE REVISION SHEETS · PURE, STATS &amp; MECHANICS</p>
      <h1>A-Level Maths Printable Cheat Sheets &amp; Worked Examples</h1>
      <p class="lead">{len(ordered_topics)} complete topic revision sheets with {total_examples} symbolically verified worked examples, common exam mistakes, practice questions with hidden solutions, and {total_videos} companion YouTube video links.</p>
      <div class="hero-bar no-print">
        <input id="q" type="search" placeholder="Filter topics (e.g. chain rule, SUVAT, binomial, trig)..." aria-label="Filter topics">
        <a class="hero-btn" href="formulas.html">Open Master Formula Sheet →</a>
      </div>
    </section>
    <div id="topic-list">
      {''.join(strand_blocks)}
    </div>
    <script>
    (function () {{
      var inp = document.getElementById('q');
      if (!inp) return;
      inp.addEventListener('input', function () {{
        var q = inp.value.trim().toLowerCase();
        document.querySelectorAll('.t-card').forEach(function (c) {{
          c.style.display = !q || c.getAttribute('data-search').indexOf(q) >= 0 ? '' : 'none';
        }});
        document.querySelectorAll('[data-strand]').forEach(function (s) {{
          var any = Array.prototype.some.call(s.querySelectorAll('.t-card'), function (c) {{ return c.style.display !== 'none'; }});
          s.style.display = any ? '' : 'none';
        }});
      }});
    }})();
    </script>
    '''
    return layout_shell(
        'A-Level Maths Printable Cheat Sheets & Worked Examples (25 Topics)',
        f'Free printable A-Level Maths revision sheets covering {len(ordered_topics)} Pure, Statistics, and Mechanics topics with {total_examples} verified worked examples and common exam mistakes.',
        f'{SITE_URL}/',
        body,
        depth=0,
    )


CSS = '''* { box-sizing: border-box; }
body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; background: #f8fafc; line-height: 1.55; }
.wrap { max-width: 1020px; margin: 0 auto; padding: 0 20px; }
a { color: #1d4ed8; }
.hdr { background: #0f172a; color: #fff; padding: 14px 0; }
.hdr-in { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; }
.brand { color: #fff; font-weight: 800; font-size: 17px; text-decoration: none; }
.nav { display: flex; gap: 18px; }
.nav a { color: #cbd5e1; text-decoration: none; font-size: 14px; font-weight: 600; }
.nav a:hover { color: #fff; }
.hero { background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); color: #fff; border-radius: 14px; padding: 28px; margin: 24px 0; }
.eyebrow { margin: 0 0 6px; font-size: 11px; letter-spacing: .12em; font-weight: 700; color: #93c5fd; }
.hero h1 { margin: 0 0 10px; font-size: 28px; line-height: 1.2; }
.lead { margin: 0 0 18px; color: #cbd5e1; font-size: 15px; max-width: 760px; }
.hero-bar { display: flex; gap: 12px; flex-wrap: wrap; }
#q { flex: 1 1 280px; padding: 11px 14px; border-radius: 8px; border: 1px solid #334155; font-size: 14px; }
.hero-btn, .print-btn { background: #16a34a; color: #fff; border: 0; border-radius: 8px; padding: 10px 16px; font-size: 14px; font-weight: 700; text-decoration: none; cursor: pointer; display: inline-block; }
.hero-btn:hover, .print-btn:hover { background: #15803d; }
.strand-sec { margin: 28px 0; }
.strand-sec h2 { font-size: 20px; margin: 0 0 12px; border-bottom: 2px solid #e2e8f0; padding-bottom: 6px; }
.t-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 14px; }
.t-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; text-decoration: none; color: inherit; display: flex; flex-direction: column; justify-content: space-between; transition: border-color .15s, box-shadow .15s; }
.t-card:hover { border-color: #3b82f6; box-shadow: 0 4px 12px rgba(15,23,42,.06); }
.t-top { display: flex; justify-content: space-between; gap: 8px; align-items: flex-start; }
.t-card h3 { margin: 0 0 8px; font-size: 16px; color: #0f172a; }
.v-badge { background: #fee2e2; color: #b91c1c; font-size: 11px; font-weight: 700; padding: 2px 7px; border-radius: 99px; white-space: nowrap; }
.card-eq { background: #f8fafc; border-radius: 6px; padding: 8px 10px; margin: 4px 0 8px; font-size: 14px; overflow-x: auto; }
.t-meta { margin: 0; font-size: 12px; color: #64748b; }
.crumb { font-size: 13px; color: #64748b; margin: 18px 0 8px; }
.crumb a { color: #475569; text-decoration: none; }
.topic-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; margin: 12px 0 20px; }
.strand-pill { display: inline-block; background: #dbeafe; color: #1e40af; font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 99px; margin-bottom: 6px; }
.topic-head h1 { margin: 0 0 4px; font-size: 28px; line-height: 1.2; }
.sub { margin: 0; color: #475569; font-size: 14px; }
.key-box { background: #eff6ff; border: 2px solid #93c5fd; border-radius: 12px; padding: 16px 20px; margin-bottom: 18px; }
.key-label { font-size: 11px; font-weight: 800; letter-spacing: .1em; color: #1d4ed8; margin-bottom: 8px; }
.key-formula { font-size: 20px; font-weight: 600; margin-bottom: 8px; overflow-x: auto; }
.recipe { margin: 0; font-size: 14.5px; color: #1e293b; }
.card, .ex-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 18px 20px; margin-bottom: 16px; }
.card h2, .sec > h2 { margin: 0 0 12px; font-size: 19px; color: #0f172a; }
.ex-card h3 { margin: 0 0 8px; font-size: 16.5px; color: #0f172a; }
.ex-sub { font-weight: 400; color: #64748b; font-size: 14px; }
.q { margin: 0 0 12px; padding: 10px 12px; background: #f8fafc; border-left: 3px solid #3b82f6; border-radius: 4px; font-size: 14.5px; }
.m-step { display: flex; gap: 10px; align-items: flex-start; margin: 8px 0; font-size: 14.5px; }
.m-num { background: #0f172a; color: #fff; width: 22px; height: 22px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 700; flex-shrink: 0; margin-top: 2px; }
.m-math { background: #f8fafc; border-radius: 8px; padding: 10px 14px; margin: 8px 0 8px 32px; font-size: 17px; overflow-x: auto; }
.m-note { margin: 8px 0; font-size: 13.5px; color: #475569; }
.m-sub { margin: 14px 0 6px; font-size: 15px; color: #1e293b; }
.steps { display: flex; flex-direction: column; gap: 6px; }
.step-row { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr); gap: 12px; padding: 7px 10px; border-bottom: 1px dashed #e2e8f0; align-items: center; }
.step-row:last-child { border-bottom: 0; }
.step-row.final { background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 6px; font-weight: 600; }
.eq { font-size: 15.5px; overflow-x: auto; }
.eq-cont { padding-left: 18px; }
.cap { font-size: 13px; color: #475569; }
.m-pair { margin-bottom: 14px; padding-bottom: 14px; border-bottom: 1px solid #e2e8f0; }
.m-pair:last-child { margin-bottom: 0; padding-bottom: 0; border-bottom: 0; }
.m-title { font-weight: 700; font-size: 14.5px; margin-bottom: 8px; }
.m-cols { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.m-wrong, .m-right { border-radius: 8px; padding: 10px 12px; font-size: 14px; }
.m-wrong { background: #fef2f2; border: 1px solid #fecaca; }
.m-right { background: #f0fdf4; border: 1px solid #bbf7d0; }
.tag-bad, .tag-ok { display: inline-block; font-size: 11px; font-weight: 800; margin-bottom: 4px; }
.tag-bad { color: #b91c1c; }
.tag-ok { color: #15803d; }
.mnote { font-size: 12.5px; color: #475569; margin-top: 4px; }
.sol-toggle summary { cursor: pointer; font-weight: 700; color: #1d4ed8; padding: 8px 0; }
.yt-card { background: #fff7ed; border-color: #fed7aa; }
.yt-main { display: inline-block; background: #dc2626; color: #fff; padding: 9px 14px; border-radius: 8px; font-weight: 700; font-size: 14px; text-decoration: none; margin-bottom: 10px; }
.yt-main:hover { background: #b91c1c; }
.yt-sub { margin: 6px 0 4px; font-size: 13px; font-weight: 700; color: #7c2d12; }
.yt-shorts ul { margin: 0; padding-left: 18px; font-size: 13.5px; }
.yt-shorts li { margin: 3px 0; }
.pager { display: flex; justify-content: space-between; flex-wrap: wrap; gap: 12px; margin: 24px 0; font-size: 14px; font-weight: 600; }
.f-tbl { width: 100%; border-collapse: collapse; font-size: 13.5px; }
.f-tbl th, .f-tbl td { border-bottom: 1px solid #e2e8f0; text-align: left; padding: 10px 8px; vertical-align: middle; }
.f-tbl th { color: #64748b; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }
.f-eq { font-size: 15px; }
.foot { border-top: 1px solid #e2e8f0; padding: 20px 0; color: #64748b; font-size: 13px; margin-top: 32px; }

/* Semantic HTML math styling */
.math { font-family: "Cambria Math", "STIX Two Math", Georgia, "Times New Roman", serif; }
.frac { display: inline-flex; flex-direction: column; vertical-align: middle; text-align: center; margin: 0 2px; font-size: .92em; line-height: 1.1; }
.frac .num { border-bottom: 1px solid currentColor; padding: 0 3px 1px; }
.frac .den { padding: 1px 3px 0; }
.binom { display: inline-flex; align-items: center; vertical-align: middle; margin: 0 2px; }
.bpar { font-size: 1.45em; font-weight: 300; line-height: 1; }
.bstack { display: inline-flex; flex-direction: column; text-align: center; font-size: .82em; line-height: 1.05; padding: 0 2px; }
.sqrt { display: inline-flex; align-items: baseline; }
.rad { font-size: 1.08em; margin-right: 1px; }
.radicand { border-top: 1px solid currentColor; padding: 0 2px; }
.ridx { font-size: .7em; margin-right: -2px; }
.op { font-style: normal; font-family: Georgia, serif; margin-right: 2px; }
.mtext { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: .9em; font-style: normal; }
.bigop { font-size: 1.25em; vertical-align: middle; }
.limop { display: inline-flex; align-items: center; vertical-align: middle; margin-right: 2px; }
.limstack { display: inline-flex; flex-direction: column; font-size: .68em; line-height: 1.05; margin-left: 1px; }
.delim { font-size: 1.08em; }
sub, sup { font-size: .74em; line-height: 0; }

@media (max-width: 680px) {
  .step-row, .m-cols { grid-template-columns: 1fr; }
}
@media print {
  body { background: #fff; font-size: 11px; }
  .no-print { display: none !important; }
  .card, .ex-card, .key-box { break-inside: avoid; border-color: #cbd5e1; padding: 10px 12px; margin-bottom: 10px; }
  .page-break { page-break-before: always; }
  details.sol-toggle[open] summary { display: none; }
}
'''


def main():
    lessons = load_lessons()
    yt_map = load_youtube_map()

    # Check every lesson is placed in a strand
    placed = {slug for _, slugs in STRANDS for slug in slugs}
    missing = sorted(set(lessons) - placed)
    if missing:
        raise RuntimeError(f'Unassigned lessons: {missing}')

    ordered = []
    for strand, slugs in STRANDS:
        for slug in slugs:
            if slug in lessons:
                ordered.append((slug, strand))

    TOPICS_DIR.mkdir(parents=True, exist_ok=True)
    for old in TOPICS_DIR.glob('*.html'):
        old.unlink()

    urls = [f'{SITE_URL}/', f'{SITE_URL}/formulas.html']

    for idx, (slug, strand) in enumerate(ordered):
        prev_item = (ordered[idx - 1][0], lessons[ordered[idx - 1][0]]['meta']['title']) if idx > 0 else None
        next_item = (ordered[idx + 1][0], lessons[ordered[idx + 1][0]]['meta']['title']) if idx + 1 < len(ordered) else None
        page_html = render_topic_page(slug, lessons[slug], strand, yt_map.get(slug), prev_item, next_item)
        (TOPICS_DIR / f'{slug}.html').write_text(page_html, encoding='utf-8')
        urls.append(f'{SITE_URL}/topics/{slug}.html')

    (DOCS / 'formulas.html').write_text(render_formulas_page(ordered, lessons), encoding='utf-8')
    (DOCS / 'index.html').write_text(render_index(ordered, lessons, yt_map), encoding='utf-8')
    (DOCS / 'style.css').write_text(CSS, encoding='utf-8')
    (DOCS / f'{INDEXNOW_KEY}.txt').write_text(INDEXNOW_KEY + '\n', encoding='utf-8')
    (DOCS / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n', encoding='utf-8')
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        sitemap.append(f'  <url><loc>{u}</loc></url>')
    sitemap.append('</urlset>\n')
    (DOCS / 'sitemap.xml').write_text('\n'.join(sitemap), encoding='utf-8')

    # Automated verification: zero raw LaTeX backslashes, zero stray $, all internal links resolve
    html_files = [DOCS / 'index.html', DOCS / 'formulas.html'] + sorted(TOPICS_DIR.glob('*.html'))
    for f in html_files:
        txt = f.read_text(encoding='utf-8')
        # Strip JSON-LD & inline script before checking visible HTML for raw LaTeX
        vis = re.sub(r'<script[^>]*>.*?</script>', '', txt, flags=re.S)
        bad_bs = re.findall(r'\\[A-Za-z]+', vis)
        assert not bad_bs, f'Raw LaTeX macro leaked in {f.name}: {bad_bs[:5]}'
        # No unrendered $math$
        assert not re.search(r'\$[^<$]+\$', vis), f'Unrendered $...$ leaked in {f.name}'
        # Check relative hrefs resolve
        for href in re.findall(r'href="([^"]+)"', vis):
            if href.startswith(('http://', 'https://', '#', 'mailto:')):
                continue
            target = (f.parent / href).resolve()
            assert target.exists(), f'Broken link {href} in {f.name}'
    print(f'Verified {len(html_files)} pages ({len(ordered)} topics), 0 raw LaTeX leaks, 0 broken links!')


if __name__ == '__main__':
    main()
