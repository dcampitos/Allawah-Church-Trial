#!/usr/bin/env python3
"""Builds the Allawah Church website from the files in content/.

Church staff edit content/ through Pages CMS (see .pages.yml). After every
save, a GitHub Action runs this script and commits the regenerated .html files.
Run it yourself with:  python3 _build/build.py
"""
import glob, hashlib, html, json, os, re, datetime, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = lambda *p: os.path.join(ROOT, 'content', *p)

def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)

SITE = load(C('site.json'))
# Today's date in Sydney (the build server runs on UTC time)
TODAY = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=float(SITE.get('utc_offset_hours') or 10))).date()

# ---------------------------------------------------------------- helpers
def esc(s):
    return html.escape(str(s or ''), quote=True)

def img(p):
    """Pages CMS saves '/images/x.jpg'; the site needs 'images/x.jpg'."""
    p = str(p or '').strip()
    return p[1:] if p.startswith('/') else p

def parse_date(s):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', str(s or ''))
    return datetime.date(int(m[1]), int(m[2]), int(m[3])) if m else None

def link(href):
    """Expand shortcuts like {directions}; returns '' for links to hidden pages."""
    h = str(href or '').strip()
    sc = {'{directions}': SITE.get('maps_link', ''), '{watch}': SITE.get('watch_link', ''),
          '{email}': 'mailto:' + SITE.get('email', '')}
    for k, v in sc.items():
        h = h.replace(k, v)
    page = h.split('#')[0].split('?')[0]
    if page.endswith('.html') and '/' not in page and page in HIDDEN:
        return ''
    return h

def ext(href):
    return href.startswith('http')

def a_attrs(href):
    return f'href="{esc(href)}"' + (' target="_blank" rel="noopener"' if ext(href) else '')

def fmt(s, accent='y', bold='strong'):
    """Simple formatting for editor text:
       *word* -> yellow   _word_ -> orange   ~word~ -> script   **word** -> bold   __word__ -> italic
       [text](link) -> link   ^ -> yellow roof   new line -> line break"""
    t = esc(s)
    links = []
    def keep(m):
        links.append((m[1], link(html.unescape(m[2]))))
        return f'\x00{len(links) - 1}\x00'
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', keep, t)
    t = re.sub(r'\*\*(.+?)\*\*', rf'<{bold}>\1</{bold}>', t)
    t = re.sub(r'\*(.+?)\*', rf'<span class="{accent}">\1</span>', t)
    t = re.sub(r'__(.+?)__', r'<em>\1</em>', t)
    t = re.sub(r'(?<![\w/])_(.+?)_(?!\w)', r'<span class="o2">\1</span>', t)
    t = re.sub(r'~(.+?)~', r'<span class="script">\1</span>', t)
    t = re.sub(r'\^(\s*)(?=\S)', lambda m: ROOF_B if m[1] == '' else ROOF_A + m[1], t)
    t = t.replace('^', ROOF_A)
    t = re.sub('\x00(\\d+)\x00', lambda m: (f'<a {a_attrs(links[int(m[1])][1])}>{links[int(m[1])][0]}</a>'
                                            if links[int(m[1])][1] else links[int(m[1])][0]), t)
    return t.replace('\r', '').replace('\n', '<br>')

def paras(s, cls, first_cls=None):
    out = []
    for i, p in enumerate([p for p in re.split(r'\n\s*\n', str(s or '').strip()) if p.strip()]):
        c = first_cls if (i == 0 and first_cls) else cls
        out.append(f'<p class="{c}">{fmt(p.strip())}</p>')
    return ''.join(out)

def svg(p, fill=False, w=2.2):
    if fill:
        return f'<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">{p}</svg>'
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{p}</svg>'

PIN = svg('<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>')
PLAY = svg('<path d="M6 4v16l14-8z"/>', fill=True)
MAIL = svg('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>')
CAL = svg('<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>')
SHARE = svg('<path d="M12 3v13M7 8l5-5 5 5"/><path d="M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/>')
SOCIAL_ICONS = {
    'instagram': svg('<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/>'),
    'facebook': svg('<path d="M14 8h3V4h-3a4 4 0 0 0-4 4v3H7v4h3v7h4v-7h3l1-4h-4V8z"/>', fill=True),
    'youtube': svg('<path d="M22 8.2a3 3 0 0 0-2.1-2.1C18 5.6 12 5.6 12 5.6s-6 0-7.9.5A3 3 0 0 0 2 8.2 31 31 0 0 0 1.6 12 31 31 0 0 0 2 15.8a3 3 0 0 0 2.1 2.1c1.9.5 7.9.5 7.9.5s6 0 7.9-.5a3 3 0 0 0 2.1-2.1 31 31 0 0 0 .4-3.8 31 31 0 0 0-.4-3.8zM10 15V9l5.2 3z"/>', fill=True),
    'spotify': svg('<circle cx="12" cy="12" r="10"/><path d="M7 9.5c3.5-1 7.5-.6 10.5 1M7.5 12.8c3-.8 6-.4 8.5 1M8 15.9c2.4-.6 4.6-.3 6.5.8"/>', w=1.8),
    'email': MAIL,
}
BTN_ICONS = {'play': PLAY, 'pin': PIN, 'calendar': CAL, 'share': SHARE}
WHATSON_ICONS = {
    'music': svg('<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>'),
    'book': svg('<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/><path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5"/>'),
    'kids': svg('<circle cx="12" cy="6" r="3"/><path d="M12 9v7M8 12h8M9 22l3-6 3 6"/>'),
    'grill': svg('<path d="M4 10h16a8 8 0 0 1-16 0zM8 18l-2 4M16 18l2 4M9 6c0-1 1-1 1-2M13 6c0-1 1-1 1-2"/>'),
    'heart': svg('<path d="M12 21s-8-5.2-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 5.8-8 11-8 11z"/>'),
    'coffee': svg('<path d="M4 8h13v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V8zM17 10h1.5a2.5 2.5 0 0 1 0 5H17M8 2v3M12 2v3"/>'),
    'people': svg('<circle cx="9" cy="8" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M15 14.5c3 0 5.5 2.3 5.5 5.5"/>'),
    'star': svg('<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>'),
}
ROOF_SVG = '<svg class="roof-svg" viewBox="0 0 110 52" aria-hidden="true"><path d="M7 45 55 9l48 36" fill="none" stroke="currentColor" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg>'
ROOF_A = f'<button type="button" class="roof roof-after" aria-label="Allawah roof" tabindex="-1">{ROOF_SVG}</button>'
ROOF_B = f'<button type="button" class="roof roof-before" aria-label="Allawah roof" tabindex="-1">{ROOF_SVG}</button>'
CHEV = '<svg class="chev" viewBox="0 0 60 90" aria-hidden="true"><path d="M8 8l26 37L8 82M28 8l26 37-26 37" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>'

def buttons(items, cls='pill', first_cls=None):
    out = []
    for i, b in enumerate(items or []):
        h = link(b.get('link'))
        if not b.get('label') or not h:
            continue
        c = first_cls if (first_cls and not out) else cls
        out.append(f'<a class="{c}" {a_attrs(h)}>{BTN_ICONS.get(b.get("icon"), "")}{esc(b["label"])}</a>')
    return out

def share_button(b, cls, label):
    if not b.get('share_button'):
        return ''
    url = link(b.get('share_link') or '')
    if b.get('share_link') and not url:
        return ''
    data = (f' data-share-url="{esc(url)}"' if url else '') + f' data-share-title="{esc(b.get("share_title"))}"' \
        f' data-share-text="{esc(b.get("share_text"))}"' + (f' data-share-image="{esc(img(b.get("share_image")))}"' if b.get('share_image') else '')
    return f'<span class="share-wrap"><button type="button" class="{cls}" data-share{data} aria-haspopup="true" aria-expanded="false">{SHARE}<span>{esc(label)}</span></button></span>'

def socials(email=True):
    out = []
    for s in SITE.get('socials', []):
        if s.get('show', True) and s.get('link'):
            out.append(f'<a class="social" href="{esc(s["link"])}" target="_blank" rel="noopener">{SOCIAL_ICONS.get(s.get("platform","").lower(), "")}{esc(s.get("label") or s.get("platform"))}</a>')
    if email and SITE.get('email'):
        out.append(f'<a class="social" href="mailto:{esc(SITE["email"])}?subject=General%20enquiry">{MAIL}{esc(SITE["email"])}</a>')
    return '<div class="socials">\n      ' + '\n      '.join(out) + '\n    </div>'

def countdown_text(dt):
    d = parse_date(dt)
    if not d:
        return ''
    n = (d - TODAY).days
    return f'{n} days to go' if n > 1 else 'Tomorrow!' if n == 1 else ''

def bg(path, pos=None):
    return f'background-image:url({esc(img(path))})' + (f';background-position:{esc(pos)}' if pos else '')

# ---------------------------------------------------------------- blocks
def b_hero_home(b, ctx):
    pm = f';--bgm:url({esc(img(b["image_phone"]))})' if b.get('image_phone') else ''
    pills = '\n      '.join(buttons(b.get('buttons')))
    return f'''<section class="h2o" id="top" style="--bg:url({esc(img(b.get('image')))}){pm}">
  <div class="h2o-in">
    <h1 class="wordmark intro"><span class="y">{esc(b.get('word_yellow'))}</span>{esc(b.get('word_white'))}</h1>
    <p class="tagline intro">{esc(b.get('tagline'))}</p>
    <div class="pills intro">
      {pills}
    </div>
  </div>
</section>'''

def b_split(b, ctx):
    left = b.get('photo_side') == 'left'
    statement = b.get('style') == 'statement'
    tag = f'<span class="tag{" red" if b.get("tag_red") else ""}">{esc(b["tag"])}</span>\n    ' if b.get('tag') else ''
    cls = 'duo' + (' flip' if left else '') + (' jc' if statement else '')
    btns = buttons(b.get('buttons'))
    pic = f'<div class="duo-pic cz" style="{bg(b.get("image"), b.get("image_position"))}" role="img" aria-label="{esc(b.get("image_alt"))}"></div>'
    if statement:
        txt = f'''<div class="duo-txt">
    {tag}<h2 class="big jc-h">{fmt(b.get('heading'))}</h2>
    {paras(b.get('text'), 'sub')}
    <div class="duo-end">{''.join(btns)}</div>
  </div>'''
    else:
        txt = f'''<div class="duo-txt{" right" if left else ""}">
    {tag}<h2 class="big">{fmt(b.get('heading'))}</h2>
    <div class="duo-end">
      {paras(b.get('text'), 'lede')}
      {''.join(btns)}
    </div>
  </div>'''
    inner = f'{pic}\n  {txt}' if left else f'{txt}\n  {pic}'
    return f'<section class="{cls}"{anchor(b)}>\n  {inner}\n</section>'

def anchor(b):
    return f' id="{esc(b["anchor"])}"' if b.get('anchor') else ''

def b_event_feature(b, ctx):
    card_link = link(b.get('card_link'))
    if b.get('card_link') and not card_link:
        return ''  # the page it promotes is switched off
    btns = ''.join(buttons(b.get('buttons'))) + share_button(b, 'pill pill-share', 'Share')
    hide = f' data-hide-after="{esc(b["hide_after"])}"' if b.get('hide_after') else ''
    stars = ' data-stars' if b.get('stars') else ''
    inv = ''
    if b.get('invite_text') or b.get('countdown_to'):
        cd = f'<span class="xm-cd" data-countdown="{esc(b["countdown_to"])}" data-tonight="{esc(b.get("on_the_day_text"))}">{countdown_text(b["countdown_to"])}</span>' if b.get('countdown_to') else ''
        inv = f'\n    <p class="xm-inv"><span>{esc(b.get("invite_text"))}</span>{cd}</p>'
    tag_el = 'a' if card_link else 'div'
    href = f' href="{esc(card_link)}"' if card_link else ''
    return f'''<section class="duo xm"{anchor(b)}{hide}>
  <div class="duo-txt">
    {f'<span class="tag red">{esc(b["tag"])}</span>' if b.get('tag') else ''}
    <h2 class="big">{fmt(b.get('heading'))}</h2>
    <div class="duo-end">
      {paras(b.get('text'), 'lede')}
      <div class="pill-row">{btns}</div>
    </div>
  </div>
  <{tag_el} class="xm-card"{href} aria-label="{esc(b.get('image_alt'))} — {esc(b.get('date_text'))}">
    <div class="xm-logo"{stars}><img src="{esc(img(b.get('image')))}" alt="{esc(b.get('image_alt'))}" width="1280" height="688"></div>
    <p class="xm-date">{esc(b.get('date_text'))}</p>{inv}
  </{tag_el}>
  <span class="xm-stripe" aria-hidden="true"></span>
</section>'''

def b_photo_band(b, ctx):
    ch = f'<span class="chevs">{CHEV}</span>' if b.get('arrows', True) else ''
    btns = ''.join(buttons(b.get('buttons')))
    row = f'\n    <div class="cta-row">{ch}{btns}</div>' if btns else ''
    return f'''<section class="band-photo"{anchor(b)} style="--bg:url({esc(img(b.get('image')))})">
  <div class="band-in">
    <h2 class="big">{fmt(b.get('heading'))}</h2>
    {paras(b.get('text'), 'sub')}{row}
  </div>
</section>'''

def b_quote(b, ctx):
    return f'''<section class="mission"{anchor(b)}>
  <blockquote><span class="q">&ldquo;</span>{fmt(b.get('text'), bold='b')}<span class="q">&rdquo;</span></blockquote>
</section>'''

def b_photo_full(b, ctx):
    soc = f'\n  <div class="socials-wrap">{socials()}</div>' if b.get('show_socials', True) else ''
    return f'''<section class="collage"{anchor(b)} aria-label="{esc(b.get('image_alt'))}">
  <div class="family cz" style="--bg:url({esc(img(b.get('image')))});--pos:{esc(b.get('image_position') or '50% 62%')}" role="img" aria-label="{esc(b.get('image_alt'))}"></div>{soc}
</section>'''

def b_events(b, ctx):
    return f'''<section class="evs"{anchor(b)} data-events-section hidden>
  <div class="evs-in">
    <h2 class="big">{fmt(b.get('heading'))}</h2>
    <div class="ev-list" data-events data-max="{int(b.get('how_many') or 3)}" data-home="{'true' if b.get('home_events_only', True) else 'false'}"></div>
  </div>
</section>'''

def b_photo_hero(b, ctx):
    sub = f'<p class="ph-s intro">{fmt(b["subtitle"], accent="o")}</p>' if b.get('subtitle') else ''
    caps = ' caps' if b.get('capitals') else ''
    return (f'<section class="ph"{anchor(b)} style="--bg:url({esc(img(b.get("image")))});--pos:{esc(b.get("image_position") or "center 40%")}">'
            f'<div class="ph-in"><h1 class="ph-t{caps} intro">{fmt(b.get("title"), accent="o")}</h1>{sub}</div></section>')

def b_text(b, ctx):
    cls = 'lt' + (' lt-intro' if b.get('style') == 'intro' else '') + (' lt-alt' if b.get('style') == 'shaded' else '')
    parts = [paras(b.get('intro'), 'lt-p')]
    for it in b.get('items') or []:
        if it.get('heading'):
            parts.append(f'<h2 class="ab"{anchor(it)}>{fmt(it["heading"])}</h2>')
        if it.get('time'):
            parts.append(f'<p class="ab-when">{esc(it["time"])}</p>')
        parts.append(paras(it.get('text'), 'lt-p'))
    parts.append(paras(b.get('outro'), 'lt-p', 'lt-p lt-gap'))
    btns = buttons(b.get('buttons'), 'pill dk')
    if btns:
        parts.append(f'<div class="lt-btns">{"".join(btns)}</div>')
    return f'<section class="{cls}"{anchor(b)}><div class="narrow">\n  ' + '\n  '.join(p for p in parts if p) + '\n</div></section>'

def b_tiles(b, ctx):
    out = []
    for i, t in enumerate(b.get('items') or []):
        if t.get('show') is False:
            continue
        n = len(out)
        when = f'<p class="g-when">{esc(t["when"])}</p>' if t.get('when') else ''
        alt = t.get('image_alt') or re.sub(r'[*_~^]', '', str(t.get('heading', ''))).replace('\n', ' ') + ' at Allawah Church'
        out.append(f'''<section class="g-tile{' flip' if n % 2 else ''}"{anchor(t)}>
  <div class="g-txt"><h2 class="g-h">{fmt(t.get('heading'))}</h2>{when}{paras(t.get('text'), 'g-p')}{''.join(buttons(t.get('buttons'), 'pill dk'))}</div>
  <div class="g-pic cz" style="{bg(t.get('image'), t.get('image_position') or '50% 50%')}" role="img" aria-label="{esc(alt)}"></div>
</section>''')
    return '\n'.join(out)

def b_watch(b, ctx):
    btns = ''.join(buttons(b.get('buttons'), 'btn', 'btn solid'))
    return f'''<section class="watch"{anchor(b)}>
  <h2 class="watch-h">{fmt(b.get('heading'))}</h2>
  <p class="watch-p">{fmt(b.get('text'))}</p>
  <div class="watch-btns">{btns}</div>
</section>'''

def b_socials_band(b, ctx):
    return f'<section class="soc-band"{anchor(b)} aria-label="Follow {esc(SITE.get("church_name"))}">{socials()}</section>'

def b_people(b, ctx):
    ppl = []
    for p in b.get('people') or []:
        if p.get('show') is False:
            continue
        bio = f'<p>{fmt(p["bio"])}</p>' if p.get('bio') else ''
        ppl.append(f'<div><div class="ph-img cz" style="background-image:url({esc(img(p.get("photo")))})" role="img" aria-label="{esc(p.get("name"))}"></div><div class="nm">{esc(p.get("name"))}</div><div class="rl">{esc(p.get("role"))}</div>{bio}</div>')
    return f'''<section class="lt lt-alt"{anchor(b)}><div class="wide">
  <h2 class="ab">{fmt(b.get('heading'))}</h2>
  {paras(b.get('intro'), 'lt-p narrow-p')}
  <div class="people">
    {''.join(ppl)}
  </div>
</div></section>'''

def b_points(b, ctx):
    pts = ''.join(f'<div class="safe-item"><h3>{esc(p.get("title"))}</h3><p>{fmt(p.get("text"))}</p></div>' for p in b.get('points') or [])
    note = f'\n  <div class="safe-note"><p>{fmt(b["note"])}</p></div>' if b.get('note') else ''
    return f'''<section class="lt"{anchor(b)}><div class="wide">
  <h2 class="ab">{fmt(b.get('heading'))}</h2>
  {paras(b.get('intro'), 'lt-p narrow-p')}
  <div class="safe-grid">
    {pts}
  </div>{note}
</div></section>'''

def b_event_page(b, ctx):
    stars = ' data-stars' if b.get('stars') else ''
    cd = ''
    if b.get('countdown_to'):
        cd = f'\n      <span data-countdown="{esc(b["countdown_to"])}" data-tonight="{esc(b.get("on_the_day_text"))}" style="background:#334F1F;color:#fff;font-weight:800;font-size:14px;padding:5px 14px;border-radius:999px">{countdown_text(b["countdown_to"])}</span>'
    facts = ''.join(
        f'<li><b>{esc(f.get("label"))}</b><span>' + (f'<a {a_attrs(link(f["link"]))}>{esc(f.get("value"))}</a>' if f.get('link') and link(f['link']) else esc(f.get('value'))) + '</span></li>'
        for f in b.get('facts') or [])
    btns = []
    if b.get('directions_button', True):
        btns.append(f'<a class="btn red" href="{esc(SITE.get("maps_link"))}&amp;travelmode=driving" target="_blank" rel="noopener">{PIN}Get directions</a>')
    if b.get('calendar_button') and ctx.get('ics'):
        btns.append(f'<a class="btn out" href="{esc(ctx["ics"])}" download>{CAL}Add to calendar</a>')
    btns.append(share_button(b, 'btn out', b.get('share_label') or 'Share invite'))
    whats = ''
    if b.get('whats_on'):
        items = ''.join(f'<li><i>{WHATSON_ICONS.get(w.get("icon"), WHATSON_ICONS["star"])}</i>{esc(w.get("text"))}</li>' for w in b['whats_on'])
        whats = f'''<h2 class="h3" style="color:#8F2124">{esc(b.get('whats_on_heading') or "What's on")}</h2>
      <ul class="xp-hl">
        {items}
      </ul>'''
    notes = ''.join(
        f'''
      <div class="notice" style="border-color:#EADCD0;{'background:#FAF7F3;' if i == 0 else ''}margin-top:{24 if i == 0 else 16}px">
        <p>{fmt(n.get('text'), bold='strong').replace('<a ', '<a style="color:#8F2124;font-weight:700" ')}</p>
      </div>''' for i, n in enumerate(b.get('notes') or []))
    return f'''<section class="page-hero" style="padding-bottom:clamp(40px,5vw,64px)">
  <div class="wrap" style="text-align:center">
    <div class="xp-logo-wrap"{stars}><img class="xp-logo" src="{esc(img(b.get('image')))}" alt="{esc(b.get('image_alt'))}" width="1280" height="688"></div>
    <p style="margin:26px 0 0;display:flex;flex-wrap:wrap;gap:10px;justify-content:center;align-items:center">
      <span style="font-weight:700;color:#8F2124">{esc(b.get('invite_text'))}</span>{cd}
    </p>
  </div>
</section>
<div class="xp-stripe"></div>
<section class="sec" style="padding-top:clamp(56px,7vw,90px)">
  <div class="wrap split" style="align-items:start">
    <div>
      <h1 class="h2" style="color:#1A1A1A">{esc(b.get('headline'))}</h1>
      <p class="lead" style="color:#4A3A34">{fmt(b.get('intro'))}</p>
      <ul class="facts">
        {facts}
      </ul>
      <div class="btns">
        {(chr(10) + '        ').join(x for x in btns if x)}
      </div>
    </div>
    <div>
      {whats}{notes}
    </div>
  </div>
</section>
<div class="xp-stripe"></div>'''

def b_connect_form(b, ctx):
    facts = ''.join(
        f'<li><b>{esc(f.get("label"))}</b><span>' + (f'<a {a_attrs(link(f["link"]))}>{esc(f.get("value"))}</a>' if f.get('link') and link(f['link']) else fmt(f.get('value'))) + '</span></li>'
        for f in b.get('facts') or [])
    chips = ''.join(f'<button type="button" class="chip" data-interest="{esc(c)}" aria-pressed="false">{esc(c)}</button>' for c in b.get('interests') or [])
    email = esc(SITE.get('email'))
    return f'''<section class="page-hero">
  <div class="wrap split" style="align-items:start">
    <div>
      <p class="kicker">{esc(b.get('kicker'))}</p>
      <h1 class="h1" style="margin-top:16px;font-size:clamp(48px,8vw,120px)">{fmt(b.get('heading'))}</h1>
      <p class="lead">{fmt(b.get('text'))}</p>
      <ul class="facts">
        {facts}
      </ul>
      <div class="btns"><a class="btn" href="{esc(SITE.get('maps_link'))}" target="_blank" rel="noopener">{PIN}Get directions</a></div>
    </div>
    <div>
      <form class="form" id="connectForm" data-to="{email}">
        <label>Name<input type="text" name="name" autocomplete="name" required></label>
        <label>Email<input type="email" name="email" autocomplete="email" required></label>
        <label>Phone (optional)<input type="tel" name="phone" autocomplete="tel"></label>
        <fieldset>
          <legend>{esc(b.get('interests_label') or "I'm interested in")}</legend>
          <div class="chips">{chips}</div>
        </fieldset>
        <label>Message<textarea name="message" rows="4"></textarea></label>
        <button type="submit" class="btn solid" style="align-self:flex-start">Send</button>
        <p class="privacy">{fmt(b.get('privacy_text'))}</p>
        <div class="thanks" id="thanks" tabindex="-1" hidden>{fmt(b.get('thanks_text'))}</div>
      </form>
    </div>
  </div>
</section>
<section class="sec" style="text-align:center;padding-top:0">
  <div class="wrap">
    <h2 class="h3">{esc(b.get('follow_heading') or 'Follow along')}</h2>
    {socials()}
  </div>
</section>'''

BLOCKS = {
    'hero_home': b_hero_home, 'split': b_split, 'event_feature': b_event_feature, 'photo_band': b_photo_band,
    'quote': b_quote, 'photo_full': b_photo_full, 'events': b_events, 'photo_hero': b_photo_hero, 'text': b_text,
    'tiles': b_tiles, 'watch': b_watch, 'socials_band': b_socials_band, 'people': b_people, 'points': b_points,
    'event_page': b_event_page, 'connect_form': b_connect_form,
}
THEME_MAIN = {'home': ' class="v2"', 'light': ' class="ip"', 'event': ' class="xp"', 'dark': ''}

# ---------------------------------------------------------------- date safety check
# Pages CMS once filled every empty date box with the day of the save, so one
# unchanged save could switch a page off. A switch-off date that is the same day
# it was saved is treated as that accident: it is ignored (the page, section or
# event stays on) and reported in the build log. To switch something off at once,
# use its "Show on website" switch instead.
SWITCH_OFF_KEYS = ('hide_after', 'ends_on')
IGNORED_DATES = []

def git(*args):
    try:
        r = subprocess.run(['git', '-C', ROOT, *args], capture_output=True, text=True, timeout=60)
        return r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None

def save_days(rel, needle):
    """The day (UTC and Sydney) on which `needle` was last added to file `rel`.
    Not committed yet, or no git history: today."""
    now = datetime.datetime.now(datetime.timezone.utc)
    when = None
    for line in (git('log', '--format=%H %cI', '-S' + needle, '--', rel) or '').splitlines():
        sha, stamp = line.split(' ', 1)
        if git('rev-parse', '--verify', '--quiet', sha + '^') is None and \
                (git('rev-parse', '--is-shallow-repository') or '').strip() == 'true':
            return set()  # partial history: this commit isn't really where it was added
        after = (git('show', f'{sha}:{rel}') or '').count(needle)
        before = (git('show', f'{sha}^:{rel}') or '').count(needle)
        if after > before:
            when = datetime.datetime.fromisoformat(stamp).astimezone(datetime.timezone.utc)
            break
    if when is None and git('rev-parse', 'HEAD') is not None and (git('status', '--porcelain', '--', rel) or '') == '':
        return set()  # committed, but its history isn't available here: can't tell, so trust it
    when = when or now
    local = when + datetime.timedelta(hours=float(SITE.get('utc_offset_hours') or 10))
    return {when.date(), local.date()}

def check_dates(data, path):
    """Removes switch-off dates that match the day they were saved."""
    rel = os.path.relpath(path, ROOT).replace(os.sep, '/')
    def walk(node, where):
        if isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, f'{where}[{i + 1}]')
        elif isinstance(node, dict):
            for key in SWITCH_OFF_KEYS:
                value = node.get(key)
                d = parse_date(value) if isinstance(value, str) else None
                if d and d in save_days(rel, json.dumps(key) + ': ' + json.dumps(value)):
                    del node[key]
                    IGNORED_DATES.append(f'{rel}: {where}{key} = {value}')
                    print(f'::warning file={rel},title=Date ignored::{where}{key} = {value} was set on the day it was saved, '
                          f'so it is ignored. Pick a later date, or use "Show on website" to switch it off now.')
            for key, value in node.items():
                if isinstance(value, (list, dict)):
                    walk(value, f'{where}{key} ')
    walk(data, '')
    return data

def load_checked(path):
    return check_dates(load(path), path)

# ---------------------------------------------------------------- page shell
def asset_version():
    h = hashlib.md5()
    for f in ('styles.css', 'site.js'):
        with open(os.path.join(ROOT, f), 'rb') as fh:
            h.update(fh.read())
    return h.hexdigest()[:10]
V = asset_version()

def icon_version():
    h = hashlib.md5()
    for f in ('favicon.ico', 'images/favicon-32.png', 'images/apple-touch-icon.png'):
        with open(os.path.join(ROOT, f), 'rb') as fh:
            h.update(fh.read())
    return h.hexdigest()[:10]
IV = icon_version()  # changes when the icons change, so browsers fetch the new ones

def head(page):
    title, desc = esc(page.get('title')), esc(page.get('description'))
    share = esc(img(page.get('share_image') or SITE.get('share_image')))
    robots = '\n<meta name="robots" content="noindex">' if SITE.get('hide_from_search') else ''
    return f'''<!doctype html>
<html lang="en-AU">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="theme-color" content="#141414">{robots}
<link rel="icon" href="images/favicon-32.png?v={IV}" sizes="32x32" type="image/png">
<link rel="icon" href="favicon.ico?v={IV}" sizes="any">
<link rel="apple-touch-icon" href="images/apple-touch-icon.png?v={IV}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(SITE.get('church_name'))}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{share}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Lato:wght@400;700;900&family=Noto+Sans:wght@300;400;700&family=Lobster&display=swap" rel="stylesheet">
<link rel="stylesheet" href="styles.css?v={V}">
</head>
<body>
'''

def header(current, over):
    lis = []
    for m in SITE.get('menu', []):
        h = link(m.get('link'))
        if m.get('show') is False or not h or not m.get('label'):
            continue
        cur = ' aria-current="page"' if h.split('#')[0] == current else ''
        lis.append(f'<li><a href="{esc(h)}"{cur}{" target=\"_blank\" rel=\"noopener\"" if ext(h) else ""}>{esc(m["label"])}</a></li>')
    links = ''.join(lis)
    logo = esc(img(SITE.get('logo')))
    return f'''<header class="sh{' over' if over else ''}">
  <a class="sh-logo" href="index.html" aria-label="{esc(SITE.get('short_name'))} home"><img src="{logo}" alt="{esc(SITE.get('short_name'))}" width="600" height="383"></a>
  <nav class="sh-links" aria-label="Main menu"><ul>{links}</ul></nav>
  <button type="button" class="sh-burger" id="menuBtn" aria-expanded="false" aria-controls="siteMenu" aria-label="Open menu"><i></i><i></i><i></i></button>
</header>
<nav class="mnu" id="siteMenu" aria-label="Menu" hidden>
  <ul>{links}</ul>
</nav>
'''

def footer_links(items):
    out = []
    for f in items or []:
        h = link(f.get('link'))
        if f.get('show') is False or not h or not f.get('label'):
            continue
        icon = SOCIAL_ICONS.get(f.get('icon') or '', '')
        out.append(f'<a{" class=\"soc\"" if icon else ""} {a_attrs(h)}>{icon}{esc(f["label"])}</a>')
    return ''.join(out)

def footer():
    logo = esc(img(SITE.get('logo')))
    return f'''<footer class="foot" style="margin-top:0">
  <div class="wrap">
    <div class="foot-grid">
      <div><img src="{logo}" alt="{esc(SITE.get('short_name'))}" width="600" height="383"></div>
      <div><span class="foot-lbl">{esc(SITE.get('footer_location_label'))}</span><br>{esc(SITE.get('venue'))}<br><a href="{esc(SITE.get('maps_link'))}" target="_blank" rel="noopener" style="text-decoration:underline;text-underline-offset:3px">{esc(SITE.get('address'))}</a></div>
      <div class="foot-links">{footer_links(SITE.get('footer_links'))}</div>
      <div class="foot-links">{footer_links(SITE.get('footer_links_2'))}</div>
    </div>
    <div class="foot-copy">{esc(SITE.get('copyright'))}</div>
  </div>
</footer>
<script src="site.js?v={V}"></script>
</body>
</html>
'''

def subnav(blocks):
    items = []
    for b in blocks:
        if b.get('show') is False:
            continue
        if b.get('_block') == 'tiles':
            items += [(t['anchor'], t['menu_label']) for t in b.get('items') or [] if t.get('show') is not False and t.get('anchor') and t.get('menu_label')]
        elif b.get('_block') == 'text' and b.get('submenu_from_headings'):
            items += [(t['anchor'], t['menu_label']) for t in b.get('items') or [] if t.get('anchor') and t.get('menu_label')]
        if b.get('anchor') and b.get('menu_label'):
            items.append((b['anchor'], b['menu_label']))
    if not items:
        return ''
    return '<nav class="subnav" aria-label="On this page">' + ''.join(f'<a href="#{esc(a)}">{esc(l)}</a>' for a, l in items) + '</nav>'

def ics_for(page, out_name):
    for b in page.get('blocks', []):
        if b.get('_block') == 'event_page' and b.get('calendar_button') and b.get('event_start'):
            def utc(s):
                m = re.match(r'(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})', s or '')
                if not m:
                    return None
                dt = datetime.datetime(*map(int, m.groups())) - datetime.timedelta(hours=int(SITE.get('utc_offset_hours', 11)))
                return dt.strftime('%Y%m%dT%H%M%SZ')
            st, en = utc(b.get('event_start')), utc(b.get('event_end') or b.get('event_start'))
            if not st:
                return None
            e = lambda s: str(s or '').replace('\\', '\\\\').replace(',', '\\,').replace(';', '\\;').replace('\n', '\\n')
            name = out_name.replace('.html', '.ics')
            ics = ('BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Allawah Community Church//Events//EN\r\nBEGIN:VEVENT\r\n'
                   f'UID:{name}@allawahchurch.com\r\nDTSTAMP:{st}\r\nDTSTART:{st}\r\nDTEND:{en}\r\n'
                   f'SUMMARY:{e(b.get("calendar_title") or page.get("title"))}\r\nLOCATION:{e(SITE.get("venue"))}, {e(SITE.get("address"))}\r\n'
                   f'DESCRIPTION:{e(b.get("calendar_description"))}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n')
            with open(os.path.join(ROOT, name), 'w', newline='') as f:
                f.write(ics)
            return name
    return None

REDIRECT = ('<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><title>{t}</title><meta name="robots" content="noindex">'
            '<meta http-equiv="refresh" content="0; url={u}"><script>location.replace("{u}")</script></head>'
            '<body><p><a href="{u}">Continue</a></p></body></html>')

# ---------------------------------------------------------------- pages
MAIN_PAGES = [('home', 'index.html'), ('about', 'about.html'), ('gatherings', 'services.html'),
              ('christmas', 'christmas.html'), ('connect', 'connect.html')]
pages = []
for key, out in MAIN_PAGES:
    pages.append((load_checked(C('pages', key + '.json')), out))
TEMPLATE_THEME = {'event-pages': 'event', 'story-pages': 'light', 'section-pages': 'light'}
for folder in ('event-pages', 'story-pages', 'section-pages'):
    for f in sorted(glob.glob(C(folder, '*.json'))):
        p = load_checked(f)
        p.setdefault('theme', TEMPLATE_THEME[folder])
        p.setdefault('submenu', folder != 'event-pages')
        slug = re.sub(r'[^a-z0-9-]+', '-', (p.get('page_address') or os.path.splitext(os.path.basename(f))[0]).lower()).strip('-')
        if slug and slug + '.html' not in [o for _, o in MAIN_PAGES]:
            pages.append((p, slug + '.html'))

def is_hidden(p):
    if p.get('show') is False:
        return True
    ha = parse_date(p.get('hide_after'))
    return bool(ha and TODAY >= ha)

HIDDEN = {out for p, out in pages if out != 'index.html' and is_hidden(p)}

# new pages can add themselves to the menu and footer
for p, out in pages:
    if out in HIDDEN or not p.get('menu_label'):
        continue
    if p.get('in_menu'):
        SITE.setdefault('menu', []).append({'label': p['menu_label'], 'link': out})
    if p.get('in_footer'):
        SITE.setdefault('footer_links', []).append({'label': p['menu_label'], 'link': out})

for page, out in pages:
    target = os.path.join(ROOT, out)
    if out in HIDDEN:
        with open(target, 'w') as f:
            f.write(REDIRECT.format(t=esc(page.get('title')), u='index.html'))
        continue
    blocks = [b for b in page.get('blocks', []) if b.get('show') is not False]
    ctx = {'ics': ics_for(page, out)}
    rendered = []
    for i, b in enumerate(blocks):
        fn = BLOCKS.get(b.get('_block'))
        if fn:
            rendered.append(fn(b, ctx))
        if i == 0 and page.get('submenu'):
            sn = subnav(blocks)
            if sn:
                rendered.append(sn)
    over = bool(blocks) and blocks[0].get('_block') == 'hero_home'
    body = '\n'.join(r for r in rendered if r)
    html_out = head(page) + header(out, over) + f'\n<main{THEME_MAIN.get(page.get("theme"), "")}>\n{body}\n</main>\n' + footer()
    with open(target, 'w') as f:
        f.write(html_out)

# events.json for the "Upcoming events" sections (worked out in the visitor's browser)
events = []
for f in sorted(glob.glob(C('events', '*.json'))):
    e = load_checked(f)
    if e.get('image'):
        e['image'] = img(e['image'])
    e['button_link'] = link(e.get('button_link')) if e.get('button_link') else ''
    events.append(e)
with open(os.path.join(ROOT, 'events.json'), 'w') as f:
    json.dump({'events': events, 'terms': SITE.get('school_terms', [])}, f, ensure_ascii=False, indent=1)

print(f'Built {len(pages)} pages ({len(HIDDEN)} hidden), {len(events)} events'
      + (f'; ignored {len(IGNORED_DATES)} date(s) set on the day they were saved' if IGNORED_DATES else ''))
