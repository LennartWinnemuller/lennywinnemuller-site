#!/usr/bin/env python3
"""Builds the site into public/. Netlify runs this on every change.

Page texts live in content/pages/*.json and updates in content/updates/*.md; both are edited at /admin.
The layout and structured data for search engines are defined here.
"""
import datetime, glob, html, json, math, os, re, shutil
from mdlite import parse_front_matter, markdown

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'public')
SITE = 'https://lennartwinnemuller.com'
PERSON_ID = SITE + '/#lenny'
NAV = [('/about/', 'About me'), ('/updates/', 'Market updates'), ('/forecasts/', 'Forecasts'), ('/portfolio/', 'Portfolio'), ('/mentorship/', 'Mentorship')]


def load(name):
    return json.load(open(os.path.join(HERE, 'content', 'pages', name + '.json'), encoding='utf-8'))


C = {n: load(n) for n in ['site', 'home', 'about', 'updates', 'program', 'mentorship', 'forecasts', 'portfolio']}
S = C['site']


def e(text):
    """Plain text field, safe for HTML text and attributes."""
    return html.escape(str(text or '').strip())


def md(text):
    return markdown(str(text or ''))


def md_inline(text):
    """Markdown for one line, without the surrounding paragraph."""
    out = markdown(str(text or '').strip())
    return out[3:-4] if out.startswith('<p>') and out.endswith('</p>') and out.count('<p>') == 1 else out


def absolute(url):
    url = str(url or '')
    return SITE + url if url.startswith('/') else url


PHOTO = absolute(C['about'].get('photo') or C['home'].get('photo'))
SOCIAL = [(name, S.get(key)) for key, name in [('instagram', 'Instagram'), ('x', 'X'), ('linkedin', 'LinkedIn'), ('substack', 'Substack')] if S.get(key)]

PERSON = {
    "@type": "Person", "@id": PERSON_ID, "name": "Lennart Winnemuller", "alternateName": ["Lenny Winnemuller", "Lenny"], "url": SITE + "/",
    "image": PHOTO, "jobTitle": "Investing, trading and market psychology specialist",
    "description": "Specialist in investing, trading and market psychology who publishes his reasoning and probabilities before the outcome and teaches thinking in probabilities and better investment decisions, through classes, writing and one-on-one mentorship. Education and coaching only, no investment advice.",
    "email": "mailto:" + S['email'],
    "address": {"@type": "PostalAddress", "addressLocality": "Amsterdam", "addressCountry": "NL"},
    "alumniOf": {"@type": "CollegeOrUniversity", "name": "University of Amsterdam"},
    "knowsAbout": ["Investing", "Finance", "Geopolitics", "Volatility", "Trading", "Long-term investing", "Probabilistic thinking", "Forecasting", "Market psychology",
                   "Investor psychology", "Behavioral finance", "Valuation", "Macroeconomics", "Portfolio management"],
    "sameAs": [url for _, url in SOCIAL],
}
WEBSITE = {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": "Lennart Winnemuller",
           "publisher": {"@id": PERSON_ID}, "inLanguage": "en"}
SERVICE = {
    "@type": "Service", "@id": SITE + "/program/#service", "name": "Six-Month Coaching Program in Long-Term Investing",
    "serviceType": "Investing education and coaching", "provider": {"@id": PERSON_ID}, "url": SITE + "/program/",
    "description": C['program']['seo_description'],
    "areaServed": "Worldwide",
}


# ---------- shared building blocks ----------

def link_button(text, href, primary=True):
    cls = 'btn' if primary else 'textlink'
    arrow = '' if primary else ' →'
    return f'<a class="{cls}" href="{e(href)}">{e(text)}{arrow}</a>'


def sec_head(title, link=None, link_text=None, tag='h2'):
    more = f'<a href="{e(link)}">{e(link_text)} →</a>' if link and link_text else ''
    return f'<div class="sec-h"><{tag}>{e(title)}</{tag}>{more}</div>'


def cta_band(eyebrow=None, title=None, text=None, button=None, link=None):
    return f'''<section class="cta-band">
    <div class="wrap">
      <div class="cta-inner">
        <div>
          <p class="kicker">{e(eyebrow or S['cta_eyebrow'])}</p>
          <h2>{e(title or S['cta_title'])}</h2>
          <p>{e(text or S['cta_text'])}</p>
        </div>
        {link_button(button or S['cta_button'], link or S['cta_link'])}
      </div>
    </div>
  </section>'''


def numbered(items, cls='numbered'):
    """Ruled, numbered list of title + text items (cards in the editor)."""
    li = ''.join(f'<li><span><b>{e(c["title"])}</b>{e(c["text"])}</span></li>' for c in items)
    return f'<ol class="{cls}">{li}</ol>'


def rules_list(items, cls='numbered two-up rules'):
    """Numbered rules: the title and a one-line summary, the full text (unchanged) behind a click."""
    li = ''
    for c in items:
        short = str(c.get('short') or '').strip()
        if short:
            li += (f'<li><span><b>{e(c["title"])}</b>{e(short)}'
                   f'<details class="rule-full"><summary>Full rule</summary><p>{e(c["text"])}</p></details></span></li>')
        else:
            li += f'<li><span><b>{e(c["title"])}</b>{e(c["text"])}</span></li>'
    return f'<ol class="{cls}">{li}</ol>'


def columns(items, label_key=None):
    """Items side by side, separated by thin vertical rules, like newspaper columns."""
    out = ''
    for c in items:
        label = f'<p class="col-label">{e(c[label_key])}</p>' if label_key else ''
        out += f'<div class="col">{label}<h3>{e(c["title"])}</h3><p>{e(c["text"])}</p></div>'
    return f'<div class="cols-ruled n{len(items) if len(items) == 5 else min(len(items), 4)}">{out}</div>'


def social_links(sep=' · '):
    links = sep.join(f'<a href="{e(url)}" rel="me noopener" target="_blank">{name}</a>' for name, url in SOCIAL)
    return f'<p class="social">{links}</p>' if links else ''


def follow_box(cls=''):
    """Email follow block. With a Substack newsletter address: an email field that opens Substack's sign-up with the email filled in.
    The email field only shows once 'substack_form_on' is ticked in Site settings; until then a 'Subscribe by email' button to the Substack sign-up page (or, without an address, to the profile). With neither: a block marked as not connected."""
    url = str(S.get('substack_url') or '').strip().rstrip('/')
    profile = str(S.get('substack_profile') or '').strip()
    title = S.get('follow_title') or 'Follow along by email'
    text = S.get('follow_text') or ''
    intro = f'<div><h2>{e(title)}</h2><p>{e(text)}</p></div>'
    if url and S.get('substack_form_on'):
        return (f'<div class="follow {cls}">{intro}'
                f'<form action="{e(url)}/subscribe" method="get" target="_blank"><input type="email" name="email" required placeholder="Your email address" aria-label="Your email address">'
                f'<button type="submit" class="btn">{e(S.get("follow_button") or "Follow by email")}</button></form>'
                f'<p class="follow-note">Opens Substack to confirm. Your email goes to Substack only, see the <a href="/privacy/">privacy policy</a>.</p></div>')
    if url:
        return (f'<div class="follow {cls}">{intro}'
                f'<p><a class="btn" href="{e(url)}/subscribe" rel="noopener" target="_blank">{e(S.get("follow_link_button") or "Subscribe by email")} →</a></p></div>')
    if profile:
        return (f'<div class="follow {cls}">{intro}'
                f'<p><a class="btn" href="{e(profile)}" rel="noopener" target="_blank">{e(S.get("follow_profile_button") or "Follow on Substack")} →</a></p></div>')
    return (f'<div class="follow not-connected {cls}"><p class="follow-flag">Preview: sign-up not connected yet</p>{intro}</div>')


def figure(src, caption, cls='figure', alt=None, eager=False):
    if not str(src or '').strip():
        return ''
    cap = f'<figcaption>{e(caption)}</figcaption>' if str(caption or '').strip() else ''
    load = '' if eager else ' loading="lazy"'
    return f'<figure class="{cls}"><img src="{e(src)}" alt="{e(alt or caption or "Lennart Winnemuller")}"{load}>{cap}</figure>'


def analytics():
    """Cloudflare Web Analytics: cookieless visitor stats. Only added once a token is set in Site settings."""
    token = str(S.get('analytics_token') or '').strip()
    if not token:
        return ''
    beacon = html.escape(json.dumps({"token": token}))
    return f"<script defer src=\"https://static.cloudflareinsights.com/beacon.min.js\" data-cf-beacon='{beacon}'></script>\n"


def page(path, title, desc, body, active=None, graph=None, announce=True, og_type='website', image=None, top=''):
    head_ld = ''
    if graph:
        head_ld = '<script type="application/ld+json">\n' + json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=2, ensure_ascii=False) + '\n</script>\n'
    current = ' aria-current="page"'
    nav = ''.join(f'<a href="{h}"{current if h == active else ""}>{t}</a>' for h, t in NAV)
    nav += f'<a class="book" href="{e(S["cta_link"])}">Book an intro call</a>'
    # The banner only shows when a banner text is filled in at /admin.
    ann = ''
    if announce and str(S.get('announce_text') or '').strip():
        link = f' · <a href="{e(S.get("announce_url") or S["cta_link"])}">{e(S.get("announce_link"))}</a>' if str(S.get('announce_link') or '').strip() else ''
        ann = f'<div class="announce">{e(S["announce_text"])}{link}</div>\n'
    fnav = ''.join(f'<a href="{h}">{t}</a>' for h, t in [('/', 'Home')] + NAV + [('/privacy/', 'Privacy policy')])
    title, desc = e(title), e(desc)
    og_image = e(absolute(image) if image else PHOTO)
    doc = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{SITE}{path}">
<meta name="google-site-verification" content="r1mPHrUc0cy2W7aTZ_JBD6tt68M-0Tei_Pd6dlZZGB8">
<meta name="google-site-verification" content="x282TAngevfbVlMyReT2LuC5fZDirSLQiM7LlxYDoL4">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/fonts/newsreader-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/styles.css">
<link rel="alternate" type="application/rss+xml" title="Market updates by Lennart Winnemuller" href="/updates/feed.xml">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{og_image}">
<meta property="og:site_name" content="Lennart Winnemuller">
<meta property="og:locale" content="en_US">
<meta name="twitter:card" content="summary_large_image">
{head_ld}{analytics()}</head>
<body>
{ann}{top}<header class="mast">
  <div class="wrap">
    <div class="mast-top"><a href="/forecasts/">Probabilities published before the outcome</a></div>
    <a class="brand" href="/">Lennart Winnemuller</a>
    <nav class="menu" aria-label="Main">{nav}</nav>
  </div>
</header>

<main>
{body}
</main>

<footer>
  <div class="wrap">
    <div class="foot">
      <div>
        <p class="foot-name">Lennart Winnemuller</p>
        <p>{e(S['footer_tagline'])}<br><a href="mailto:{e(S['email'])}">{e(S['email'])}</a></p>
        {social_links()}
      </div>
      <nav class="fnav" aria-label="Footer">{fnav}</nav>
    </div>
    <div class="disclaimer">{md(S['disclaimer'])}</div>
    <p>© {datetime.date.today().year} Lennart Winnemuller</p>
  </div>
</footer>
</body>
</html>
'''
    rel = path.strip('/')
    dest = os.path.join(OUT, rel, 'index.html') if rel else os.path.join(OUT, 'index.html')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'w', encoding='utf-8').write(doc)


def load_posts():
    posts = []
    for f in glob.glob(os.path.join(HERE, 'content', 'updates', '*.md')):
        m, body = parse_front_matter(open(f, encoding='utf-8').read())
        d = datetime.date.fromisoformat(str(m['date'])[:10])
        year, week, _ = d.isocalendar()
        slug = os.path.basename(f)[:-3]
        # Optional short URL set in the editor; the file name stays the same.
        url = re.sub(r'[^a-z0-9]+', '-', str(m.get('url') or '').lower()).strip('-')
        posts.append({
            'date': d.isoformat(),
            # Optional 'updated' date in the front matter, for posts edited after publishing.
            'updated': str(m.get('updated') or d.isoformat())[:10],
            'date_label': d.strftime('%A ') + str(d.day) + d.strftime(' %B %Y'),
            'week': f'Week {week}, {year}',
            'title': str(m['title']).strip(),
            'description': str(m.get('description', '')).strip(),
            # Optional title for Google and the browser tab; the headline on the page stays 'title'.
            'seo_title': str(m.get('seo_title') or '').strip(),
        # Optional line under the headline; without it the page shows the description there.
        'subtitle': str(m.get('subtitle') or '').strip(),
            'body': markdown(body),
            'cover': str(m.get('image') or '').strip(),
            # Picture for lists and social media: the image field, or else the first image in the text.
            'image': str(m.get('image') or '').strip() or (re.search(r'!\[[^\]]*\]\(([^)\s]+)\)', body) or [None, ''])[1],
            'slug': slug,
            'path': f"/updates/{url or slug}/",
            'old_path': f"/updates/{slug}/" if url and url != slug else None,
        })
    posts.sort(key=lambda p: (p['date'], p['slug']), reverse=True)
    return posts


POSTS = load_posts()



def post_meta(p, short=False):
    if short:
        return f'<p class="date"><time datetime="{p["date"]}">{p["date_label"].split(" ", 1)[1]}</time></p>'
    return f'<p class="date"><time datetime="{p["date"]}">{p["week"]} · {p["date_label"]}</time></p>'


def front_page(posts):
    """The latest updates laid out like the front page of a newspaper."""
    if not posts:
        return '<p class="muted">The first update is published soon.</p>'
    lead, rest = posts[0], posts[1:4]
    img = f'<a href="{lead["path"]}" tabindex="-1"><img src="{e(lead["image"])}" alt="" loading="lazy"></a>' if lead['image'] else ''
    out = f'<article class="lead-story">{img}{post_meta(lead, True)}<h3><a href="{lead["path"]}">{e(lead["title"])}</a></h3><p>{e(lead["description"])}</p></article>'
    groups = [rest[:1], rest[1:]] if len(rest) > 1 else [rest]
    for g in groups:
        if not g:
            continue
        items = ''.join(f'<div class="story">{post_meta(p, True)}<h3><a href="{p["path"]}">{e(p["title"])}</a></h3>' + (f'<p>{e(p["description"])}</p>' if i == 0 else '') + '</div>' for i, p in enumerate(g))
        out += f'<article>{items}</article>'
    return f'<div class="front">{out}</div>'


def post_list(posts):
    if not posts:
        return '<p class="muted">The first update is published soon.</p>'
    items = ''
    for p in posts:
        thumb = f'<a class="thumb" href="{p["path"]}" tabindex="-1"><img src="{e(p["image"])}" alt="" loading="lazy"></a>' if p['image'] else ''
        items += f'<li class="{"has-thumb" if thumb else ""}"><div>{post_meta(p)}<h2><a href="{p["path"]}">{e(p["title"])}</a></h2><p>{e(p["description"])}</p></div>{thumb}</li>'
    return f'<ul class="post-list">{items}</ul>'


def build_home():
    h = C['home']
    facts = ''.join(f'<div><b>{e(f["title"])}</b>{e(f["text"])}</div>' for f in h.get('about_facts', []))
    quote = ''
    if str(h.get('quote') or '').strip():
        quote = f'''
  <section class="quote-sec">
    <div class="wrap"><blockquote class="pull">“{e(h['quote'])}”<cite>{e(h.get('quote_author') or 'Lennart Winnemuller')}</cite></blockquote></div>
  </section>'''
    challenge = ''
    if str(h.get('challenge_label') or '').strip():
        n = len(FORECASTS)
        resolved = sum(1 for r in FORECASTS if r['outcome'] != 'open')
        status = '' if not n else f'<span>{n} forecast{"s" if n != 1 else ""} on the record · {resolved} resolved</span>'
        challenge = f'''<div class="challenge">
  <div class="wrap challenge-row">
    <p class="challenge-label">{e(h['challenge_label'])}{status}</p>
    <p class="challenge-text">{e(h.get('challenge_text') or '')}</p>
    <a class="challenge-link" href="/forecasts/">{e(h.get('challenge_button') or 'See the forecast log')} →</a>
  </div>
</div>
'''
    body = f'''
  <section class="opening">
    <div class="wrap"><div class="opening-grid">
      <div>
        {f'<p class="kicker">{e(h["hero_eyebrow"])}</p>' if str(h.get('hero_eyebrow') or '').strip() else ''}
        <h1>{md_inline(h['hero_title'])}</h1>
        {f'<p class="deck">{e(h["hero_subtitle"])}</p>' if str(h.get('hero_subtitle') or '').strip() else ''}
        <p class="hero-text">{e(h['hero_text'])}</p>
        <div class="actions">{link_button(h['hero_button'], '#teaching')}{link_button(h['hero_button_call'], '/mentorship/', False)}</div>
      </div>
      {figure(h.get('hero_photo'), h.get('hero_caption'), 'figure tall', eager=True)}
    </div></div>
  </section>

  <section id="teaching">
    <div class="wrap">
      {sec_head(h['teach_eyebrow'])}
      <h3 class="subhead">{e(h['teach_title'])}</h3>
      <p class="deck small">{e(h['teach_intro'])}</p>
      {columns(h['teach_topics'])}
    </div>
  </section>

  <section id="updates">
    <div class="wrap">
      {sec_head(h['updates_title'], '/updates/', h['updates_button'])}
      {front_page(POSTS)}
      {follow_box()}
    </div>
  </section>

  <section id="about">
    <div class="wrap">
      {sec_head(h['about_eyebrow'], '/about/', h['about_button'])}
      <div class="about-grid">
        {figure(h['photo'], None, 'figure portrait', alt='Portrait of Lennart Winnemuller')}
        <div class="body">
          <h3>{e(h['about_title'])}</h3>
          {md(h['about_text'])}
        </div>
        <div class="facts">{facts}</div>
      </div>
    </div>
  </section>
{quote}
  <section id="program">
    <div class="wrap">
      {sec_head(h['program_eyebrow'], '/mentorship/', 'Mentorship')}
      <div class="program-grid">
        {figure(h.get('program_photo'), h.get('program_caption'))}
        <div>
          <h3 class="subhead">{e(h['program_title'])}</h3>
          <p class="deck small">{e(h['program_intro'])}</p>
          {numbered(h['program_cards'])}
          <p>{link_button(h['program_button'], '/program/', False)}</p>
        </div>
      </div>
    </div>
  </section>

  {cta_band()}
'''
    page('/', h['seo_title'], h['seo_description'], body, graph=[WEBSITE, PERSON, SERVICE], top=challenge)


def build_about():
    a = C['about']
    photos = a.get('photos', [])
    gallery = ''.join(figure(f['image'], f.get('caption')) for f in photos)
    body = f'''
  <section class="pagehead">
    <div class="wrap about-head">
      {figure(a['photo'], None, 'figure portrait', alt='Portrait of Lennart Winnemuller', eager=True)}
      <div>
        <p class="kicker">{e(a['eyebrow'])}</p>
        <h1>{e(a['title'])}</h1>
        <div class="body dropcap">{md(a['text'])}</div>
        {social_links()}
      </div>
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head(a['photos_title'])}
      <div class="gallery n{min(len(photos), 3)}">{gallery}</div>
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head(a.get('approach_title', ''))}
      <div class="approach">
        <div class="essay">{md(a.get('approach_text', ''))}</div>
        {columns(a.get('expertise', []))}
      </div>
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head(a['section_title'])}
      <div class="essay">{md(a['section_text'])}</div>
    </div>
  </section>

  {cta_band()}
'''
    page('/about/', a['seo_title'], a['seo_description'], body, active='/about/', graph=[PERSON])


def build_updates():
    u = C['updates']
    body = f'''
  <section class="pagehead">
    <div class="wrap">
      <p class="kicker">{e(u['eyebrow'])}</p>
      <h1>{e(u['title'])}</h1>
      <p class="deck">{e(u['intro'])}</p>
    </div>
  </section>
  <section class="tight">
    <div class="wrap">
      {post_list(POSTS)}
      <p class="muted small"><a href="/updates/feed.xml">RSS feed</a></p>
    </div>
  </section>
  {cta_band()}
'''
    blog = {"@type": "Blog", "@id": SITE + "/updates/#blog", "name": "Market updates by Lennart Winnemuller", "url": SITE + "/updates/", "author": {"@id": PERSON_ID}, "inLanguage": "en"}
    page('/updates/', u['seo_title'], u['seo_description'], body, active='/updates/', graph=[blog, PERSON])


def build_program():
    p = C['program']
    highlights = ''.join(f'<li>{e(t)}</li>' for t in p['highlights'])
    for_points = ''.join(f'<li>{e(t)}</li>' for t in p['for_points'])
    notfor_points = ''.join(f'<li>{e(t)}</li>' for t in p['notfor_points'])
    modules = ''.join(f'<tr{" class=review" if not m["title"][:1].isdigit() else ""}><td>{e(m["weeks"])}</td><th scope="row">{e(m["title"])}</th><td>{e(m["defense"])}</td><td>{e(m["portfolio"])}</td></tr>' for m in p['modules'])
    faq_html = ''.join(f'<details><summary>{e(f["question"])}</summary>{md(f["answer"])}</details>\n      ' for f in p['faq'])
    faq_ld = {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f['question'], "acceptedAnswer": {"@type": "Answer", "text": f['answer']}} for f in p['faq']]}
    body = f'''
  <section class="opening">
    <div class="wrap"><div class="opening-grid">
      <div>
        <p class="kicker">{e(p['eyebrow'])}</p>
        <h1>{e(p['title'])}</h1>
        <p class="deck">{e(p['intro'])}</p>
        <ul class="ruled">{highlights}</ul>
        <div class="actions">{link_button(p['cta_button'], p['cta_link'])}</div>
      </div>
      {figure(p.get('hero_photo'), p.get('hero_caption'), 'figure tall', eager=True)}
    </div></div>
  </section>

  <section>
    <div class="wrap two-text">
      <div>
        {sec_head(p['why_title'])}
        <div class="body">{md(p['why_text'])}</div>
      </div>
      <div>
        {sec_head(p['learn_title'])}
        <div class="body">{md(p['learn_text'])}</div>
      </div>
    </div>
  </section>

  <section>
    <div class="wrap two-text">
      <div>
        {sec_head(p['for_title'], tag='h2')}
        <ul class="ruled yes">{for_points}</ul>
      </div>
      <div>
        {sec_head(p['notfor_title'], tag='h2')}
        <ul class="ruled no">{notfor_points}</ul>
      </div>
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head(p['req_title'])}
      {columns(p['requirements'])}
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head(p['year_title'])}
      <p class="deck small">{e(p['year_intro'])}</p>
      {columns(p['quarters'], 'label')}
      <details class="modules">
        <summary>{e(p['modules_button'])}</summary>
        <div class="table-scroll">
          <table>
            <thead><tr><th scope="col">Weeks</th><th scope="col">Module</th><th scope="col">Thesis defense or review</th><th scope="col">Paper portfolio</th></tr></thead>
            <tbody>{modules}</tbody>
          </table>
        </div>
      </details>
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head(p['how_title'])}
      {numbered(p['how'], 'numbered two-up')}
    </div>
  </section>

  <section>
    <div class="wrap program-grid">
      {figure(p.get('deliverables_photo'), p.get('deliverables_caption'))}
      <div>
        {sec_head(p['deliverables_title'])}
        <p class="deck small">{e(p['deliverables_intro'])}</p>
        {numbered(p['deliverables'])}
      </div>
    </div>
  </section>

  <section class="quote-sec">
    <div class="wrap">
      <h2 class="center-title">{e(p['assessed_title'])}</h2>
      <div class="pull small">{md(p['assessed_text'])}</div>
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head(p['coach_eyebrow'], '/about/', p['coach_button'])}
      <div class="about-grid two">
        {figure(p['coach_photo'], None, 'figure portrait', alt='Lennart Winnemuller teaching')}
        <div class="body dropcap">
          <h3>{e(p['coach_title'])}</h3>
          {md(p['coach_text'])}
        </div>
      </div>
    </div>
  </section>

  <section class="faq">
    <div class="wrap narrow">
      {sec_head(p['faq_title'])}
      {faq_html}
    </div>
  </section>

  {cta_band(p['cta_eyebrow'], p['cta_title'], p['cta_text'], p['cta_button'], p['cta_link'])}
'''
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Mentorship", "item": SITE + "/mentorship/"},
        {"@type": "ListItem", "position": 2, "name": p['title'], "item": SITE + "/program/"}]}
    page('/program/', p['seo_title'], p['seo_description'], body, active='/mentorship/', graph=[SERVICE, faq_ld, crumbs, PERSON])


def build_mentorship():
    m, h = C['mentorship'], C['home']
    body = f'''
  <section class="pagehead">
    <div class="wrap narrow">
      <p class="kicker">{e(m['eyebrow'])}</p>
      <h1>{e(m['title'])}</h1>
      <p class="deck">{e(m['intro'])}</p>
    </div>
  </section>

  <section id="program">
    <div class="wrap">
      {sec_head(m['program_eyebrow'], '/program/', m['program_button'])}
      <div class="program-grid">
        {figure(h.get('program_photo'), h.get('program_caption'))}
        <div>
          <h2 class="subhead">{e(h['program_title'])}</h2>
          <p class="deck small">{e(h['program_intro'])}</p>
          {numbered(h['program_cards'])}
          <div class="actions">{link_button(m['program_button'], '/program/')}{link_button(S['cta_button'], S['cta_link'], False)}</div>
          <p class="muted small">{e(m['note'])}</p>
        </div>
      </div>
    </div>
  </section>
'''
    page('/mentorship/', m['seo_title'], m['seo_description'], body, active='/mentorship/', graph=[SERVICE, PERSON])


def captioned_images(body_html):
    """Turns a Markdown image on its own line into a figure with its description as caption."""
    # An image without a description, or a video, followed directly by a paragraph that is entirely italic
    # takes that paragraph as its caption.
    def fig(m):
        src, alt, cap = m.group(1), m.group(2), None
        if not alt and m.group(3):
            cap = m.group(4)
            alt = html.escape(html.unescape(re.sub(r'<[^>]+>', '', cap)))
        elif alt:
            cap = alt
        rest = m.group(3) if m.group(3) and cap != m.group(4) else ''
        return (f'<figure class="figure"><img src="{src}" alt="{alt}" loading="lazy">'
                + (f'<figcaption>{cap}</figcaption>' if cap else '') + '</figure>' + rest)
    body_html = re.sub(r'<p><img src="([^"]+)" alt="([^"]*)"></p>(\n<p><em>((?:(?!</?p>).)*?)</em></p>)?', fig, body_html)
    return re.sub(r'</div></figure>\n<p><em>((?:(?!</?p>).)*?)</em></p>', r'</div><figcaption>\1</figcaption></figure>', body_html)


def build_post(p):
    article = {"@type": "BlogPosting", "@id": SITE + p['path'] + "#article", "headline": p['title'],
               "description": p['description'], "datePublished": p['date'], "author": {"@id": PERSON_ID},
               "publisher": {"@id": PERSON_ID}, "isPartOf": {"@id": SITE + "/updates/#blog"},
               "dateModified": p['updated'], "mainEntityOfPage": SITE + p['path'], "inLanguage": "en",
               "image": absolute(p['image']) if p['image'] else PHOTO}
    crumbs = {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": "Market updates", "item": SITE + "/updates/"},
        {"@type": "ListItem", "position": 3, "name": p['title'], "item": SITE + p['path']}]}
    # Links to other updates keep readers (and search engines) moving through the site.
    others = [q for q in POSTS if q['path'] != p['path']][:3]
    more = ''
    if others:
        items = ''.join(f'<li>{post_meta(q, True)}<a href="{q["path"]}">{e(q["title"])}</a></li>' for q in others)
        more = f'<nav class="more-updates" aria-label="More market updates"><h2>More market updates</h2><ul>{items}</ul></nav>'
    body = f'''
  <article class="post">
    <header class="post-head">
      <div class="wrap prose">
        <p class="kicker"><a href="/updates/">Market updates</a> · {p['week']}</p>
        <h1>{e(p['title'])}</h1>
        <p class="deck">{e(p['subtitle'] or p['description'])}</p>
        <p class="byline">By <a href="/about/">Lennart Winnemuller</a> · <time datetime="{p['date']}">{p['date_label']}</time></p>
      </div>
    </header>
    <div class="wrap prose">
      {figure(p['cover'], None, 'figure cover', alt=p['title'], eager=True) if p['cover'] and p['cover'] not in p['body'] else ''}
      {captioned_images(p['body'])}
      <p class="post-disclaimer">{e(S['update_disclaimer'])}</p>
      {follow_box('in-post')}
      {more}
      <p><a class="textlink" href="/updates/">← All market updates</a></p>
    </div>
  </article>
  {cta_band()}
'''
    page(p['path'], p['seo_title'] or f"{p['title']} | Lennart Winnemuller", p['description'], body,
         active='/updates/', graph=[article, crumbs, PERSON], og_type='article', image=p['image'])


# ---------- forecast log ----------

MIN_SKILL_N = 30   # the headline skill score only shows from this many scored forecasts on
MIN_SUB_N = 10     # per month / per category


def num_or_none(v):
    return float(v) if v not in (None, '') else None


def load_forecasts():
    """The public forecast log: content/forecasts/log.json is the single source."""
    data = json.load(open(os.path.join(HERE, 'content', 'forecasts', 'log.json'), encoding='utf-8'))
    rows = []
    for f in data.get('forecasts', []):
        r = dict(f)
        r['type'] = str(f.get('type') or 'binary').strip().lower()
        r['outcome'] = str(f.get('outcome') or 'open').strip().lower()
        r['brier'] = r['mbrier'] = r['o'] = r['m'] = r['clv'] = r['hit'] = None
        if r['type'] == 'range':
            r['low'], r['high'], r['actual'] = num_or_none(f.get('low')), num_or_none(f.get('high')), num_or_none(f.get('actual'))
            r['conf'] = float(f.get('probability') or 80) / 100
            if r['outcome'] == 'resolved' and r['actual'] is not None:
                r['hit'] = r['low'] <= r['actual'] <= r['high']
        else:
            r['p'] = float(f['probability']) / 100
            r['m'] = num_or_none(f.get('benchmark'))
            r['m'] = r['m'] / 100 if r['m'] is not None else None
            close = num_or_none(f.get('closing'))
            # Closing line value: did the market price move towards my side after I logged it?
            if close is not None and r['m'] is not None and r['p'] != r['m']:
                r['clv'] = (close / 100 - r['m']) * (1 if r['p'] > r['m'] else -1) > 0
            o = {'yes': 1, 'no': 0}.get(r['outcome'])
            r['o'] = o
            if o is not None:
                r['brier'] = (r['p'] - o) ** 2
                r['mbrier'] = (r['m'] - o) ** 2 if r['m'] is not None else None
                r['hit'] = (r['p'] > .5) == (o == 1) if r['p'] != .5 else None
        rows.append(r)
    rows.sort(key=lambda r: (r['date'], r['id']), reverse=True)
    return rows


def skill_interval(vs, n_boot=4000):
    """90% bootstrap interval of the skill score: how sure can we be it isn't luck?"""
    import random
    rng = random.Random(42)
    k, out = len(vs), []
    for _ in range(n_boot):
        s = [vs[rng.randrange(k)] for _ in range(k)]
        mk = sum(r['mbrier'] for r in s)
        if mk > 0:
            out.append(1 - sum(r['brier'] for r in s) / mk)
    out.sort()
    return (out[int(.05 * len(out))], out[int(.95 * len(out)) - 1]) if out else (None, None)


def forecast_scores(rows, interval=False):
    scored = [r for r in rows if r['brier'] is not None]
    vs = [r for r in scored if r['mbrier'] is not None]
    out = {'n': len(scored), 'brier': None, 'n_vs': len(vs), 'mine_vs': None, 'market': None, 'skill': None, 'lo': None, 'hi': None}
    if scored:
        out['brier'] = sum(r['brier'] for r in scored) / len(scored)
    if vs:
        out['mine_vs'] = sum(r['brier'] for r in vs) / len(vs)
        out['market'] = sum(r['mbrier'] for r in vs) / len(vs)
        out['skill'] = 1 - out['mine_vs'] / out['market'] if out['market'] > 0 else None
        if interval and len(vs) >= MIN_SKILL_N:
            out['lo'], out['hi'] = skill_interval(vs)
    return out


def fmt_num(x, digits=3, signed=False):
    if x is None:
        return '–'
    return (f'{x:+.{digits}f}' if signed else f'{x:.{digits}f}').replace('-', '−')


def fmt_val(x):
    return '–' if x is None else (f'{x:,.0f}' if abs(x) >= 100 else f'{x:,.2f}'.rstrip('0').rstrip('.'))


def fmt_date(d):
    d = datetime.date.fromisoformat(str(d)[:10])
    return f'{d.day} {d.strftime("%b %Y")}'


def benchmark_cell(r):
    label = str(r.get('benchmark_label') or 'none').strip().lower()
    if r['m'] is None:
        return f'<span class="muted">{e(label)}</span>'
    return f'{r["m"] * 100:.0f}% <span class="muted">{e(label)}</span>'


def source_link(r):
    """Link to where the forecast was published: my own article ("analysis") or a post on X."""
    url = str(r.get('source') or '').strip()
    if not url:
        return ''
    own = url.startswith('/') or url.startswith(SITE)
    if own:
        url = url[len(SITE):] if url.startswith(SITE) else url
        return f'<a class="src" href="{e(url)}">Read my analysis →</a>'
    return f'<a class="src" href="{e(url)}" rel="noopener" target="_blank">Post on X →</a>'


def question_cell(r):
    why = str(r.get('why') or '').strip()
    link = source_link(r)
    why = f'<span class="why">{e(why)} {link}</span>' if why else (f'<span class="why">{link}</span>' if link else '')
    rule = f'<span class="rule">{e(r["resolution"])}</span>' if str(r.get('resolution') or '').strip() else ''
    return f'<th scope="row">{e(r["question"])}{why}{rule}</th>'


def mark(hit):
    return '' if hit is None else (' <span class="hit">✓</span>' if hit else ' <span class="miss">✕</span>')


def forecast_table(rows, resolved):
    rows = [r for r in rows if r['type'] != 'range']
    if not rows:
        return '<p class="muted">' + ('Resolved questions appear here, hits and misses alike.' if resolved else 'New forecasts appear here first.') + '</p>'
    head = '<th scope="col">Logged</th><th scope="col">Question</th><th scope="col">Category</th><th scope="col" class="num">My %</th><th scope="col">Benchmark</th>'
    head += '<th scope="col">Outcome</th><th scope="col" class="num">Brier</th><th scope="col" class="num">Market Brier</th>' if resolved else '<th scope="col">Resolves</th>'
    body = ''
    for r in rows:
        cells = (f'<td data-label="Logged"><time datetime="{e(r["date"])}">{fmt_date(r["date"])}</time></td>{question_cell(r)}'
                 f'<td data-label="Category">{e(r.get("category"))}</td><td class="num key" data-label="My %">{r["p"] * 100:.0f}%</td><td class="key" data-label="Benchmark">{benchmark_cell(r)}</td>')
        if resolved:
            cells += f'<td data-label="Outcome">{e(r["outcome"].capitalize())}{mark(r["hit"])}' + (f'<span class="rule">{fmt_date(r["resolved_on"])}</span>' if r.get('resolved_on') else '') + '</td>'
            cells += f'<td class="num" data-label="Brier">{fmt_num(r["brier"])}</td><td class="num" data-label="Market Brier">{fmt_num(r["mbrier"])}</td>'
        else:
            cells += f'<td data-label="Resolves">{fmt_date(r["resolves"])}</td>'
        body += f'<tr id="f-{e(r["id"])}">{cells}</tr>'
    return f'<div class="table-scroll"><table class="log cards"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def range_table(rows):
    rows = [r for r in rows if r['type'] == 'range']
    if not rows:
        return '<p class="muted">Range forecasts ("80% sure it ends between X and Y") appear here. They are scored on how often the outcome lands inside the range.</p>'
    head = '<th scope="col">Logged</th><th scope="col">Question</th><th scope="col">Category</th><th scope="col">My range</th><th scope="col" class="num">Confidence</th><th scope="col">Resolves</th><th scope="col">Outcome</th>'
    body = ''
    for r in rows:
        unit = e(r.get('unit') or '')
        band = f'{fmt_val(r["low"])} – {fmt_val(r["high"])} {unit}'.strip()
        out = '<span class="muted">open</span>' if r['outcome'] == 'open' else ('<span class="muted">void</span>' if r['outcome'] == 'void' else f'{fmt_val(r["actual"])} {unit}{mark(r["hit"])}')
        body += (f'<tr id="f-{e(r["id"])}"><td><time datetime="{e(r["date"])}">{fmt_date(r["date"])}</time></td>{question_cell(r)}<td>{e(r.get("category"))}</td>'
                 f'<td>{band}</td><td class="num">{r["conf"] * 100:.0f}%</td><td>{fmt_date(r["resolves"])}</td><td>{out}</td></tr>')
    done = [r for r in rows if r['hit'] is not None]
    summary = ''
    for c in sorted({r['conf'] for r in done}):
        g = [r for r in done if r['conf'] == c]
        summary += f'<li>{c * 100:.0f}% ranges: the outcome landed inside {sum(r["hit"] for r in g)} of {len(g)} times ({sum(r["hit"] for r in g) / len(g) * 100:.0f}%)</li>'
    summary = f'<ul class="ruled small">{summary}</ul>' if summary else ''
    return f'<div class="table-scroll"><table class="log"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>{summary}'


def resolved_month(r):
    return str(r.get('resolved_on') or r['resolves'])[:7]


def sub_skill(s):
    return fmt_num(s['skill'], 2, True) if s['n_vs'] >= MIN_SUB_N else f'<span class="muted">n &lt; {MIN_SUB_N}</span>'


def group_table(rows, key, first_col, label_fn, empty):
    scored = [r for r in rows if r['brier'] is not None]
    groups = sorted({key(r) for r in scored})
    if not groups:
        return f'<p class="muted">{empty}</p>'
    body = ''
    for g in groups:
        s = forecast_scores([r for r in scored if key(r) == g])
        body += f'<tr><th scope="row">{e(label_fn(g))}</th><td class="num">{s["n"]}</td><td class="num">{fmt_num(s["brier"])}</td><td class="num">{fmt_num(s["market"])}</td><td class="num">{sub_skill(s)}</td></tr>'
    head = f'<th scope="col">{first_col}</th><th scope="col" class="num">Scored</th><th scope="col" class="num">My Brier</th><th scope="col" class="num">Market Brier</th><th scope="col" class="num">Skill vs market</th>'
    return f'<div class="table-scroll"><table class="log narrow-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def calibration_chart(rows):
    """Dots: per 10% band, the average probability I gave against how often it happened. On the diagonal = well calibrated."""
    scored = [r for r in rows if r['o'] is not None]
    if not scored:
        return '<p class="muted">The calibration chart fills in as questions resolve. When I say 80%, it should happen about 8 times out of 10: dots on the diagonal.</p>'
    W, H, L, B, T, R = 420, 360, 46, 42, 14, 14
    pw, ph = W - L - R, H - T - B
    x = lambda v: L + v * pw
    y = lambda v: T + (1 - v) * ph
    grid = ''
    for t in (0, .25, .5, .75, 1):
        grid += f'<line x1="{x(0)}" x2="{x(1)}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="cg"/><text x="{L - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{t * 100:.0f}%</text>'
        grid += f'<text x="{x(t):.1f}" y="{H - B + 18}" text-anchor="middle">{t * 100:.0f}%</text>'
    dots, rows_html = '', ''
    for i in range(10):
        lo, hi = i / 10, (i + 1) / 10
        b = [r for r in scored if lo <= r['p'] < hi or (i == 9 and r['p'] == 1)]
        if not b:
            continue
        said = sum(r['p'] for r in b) / len(b)
        happened = sum(r['o'] for r in b) / len(b)
        rad = 5 + min(len(b), 30) ** .5 * 1.6
        tip = f'Said {lo * 100:.0f}–{hi * 100:.0f}% (average {said * 100:.0f}%): happened {happened * 100:.0f}% of {len(b)} forecasts'
        dots += f'<circle cx="{x(said):.1f}" cy="{y(happened):.1f}" r="{rad:.1f}" class="cd"><title>{tip}</title></circle>'
        rows_html += f'<tr><th scope="row">{lo * 100:.0f}–{hi * 100:.0f}%</th><td class="num">{len(b)}</td><td class="num">{said * 100:.0f}%</td><td class="num">{happened * 100:.0f}%</td></tr>'
    svg = (f'<svg class="calib" viewBox="0 0 {W} {H}" role="img" aria-label="Calibration chart: probability I gave against how often it happened">'
           f'{grid}<line x1="{x(0)}" y1="{y(0)}" x2="{x(1)}" y2="{y(1)}" class="cdiag"/>'
           f'<text x="{x(.97):.1f}" y="{y(.97) + 16:.1f}" text-anchor="end" class="cnote">perfect calibration</text>{dots}'
           f'<text x="{L + pw / 2}" y="{H - 4}" text-anchor="middle" class="caxis">Probability I gave</text>'
           f'<text transform="translate(12 {T + ph / 2}) rotate(-90)" text-anchor="middle" class="caxis">How often it happened</text></svg>')
    table = (f'<details class="modules"><summary>Show as table</summary><div class="table-scroll"><table class="log narrow-table"><thead><tr><th scope="col">I said</th>'
             f'<th scope="col" class="num">Forecasts</th><th scope="col" class="num">Average %</th><th scope="col" class="num">Happened</th></tr></thead><tbody>{rows_html}</tbody></table></div></details>')
    return svg + '<p class="muted small">Bigger dot = more forecasts. Hover a dot for the numbers.</p>' + table


def proof_list():
    """Every saved version of the log and the rules with its OpenTimestamps proof (made by the GitHub workflow)."""
    files = glob.glob(os.path.join(HERE, 'static', 'forecasts', 'proofs', '*-*.json'))
    files.sort(key=lambda f: os.path.basename(f).rsplit('-', 1)[1], reverse=True)
    if not files:
        return '<p class="muted">Timestamping starts with the first forecast. From then on, every version of the log and its proof appears here.</p>'
    import hashlib
    labels = {'log': 'forecast log', 'rules': 'forecast rules', 'portfolio': 'portfolio log', 'portfolio_rules': 'portfolio rules'}
    items = ''
    for f in files[:12]:
        name = os.path.basename(f)
        kind, stamp = name[:-5].rsplit('-', 1)
        try:
            when = datetime.datetime.strptime(stamp, '%Y%m%dT%H%M%SZ').strftime('%d %b %Y, %H:%M UTC')
        except ValueError:
            when = stamp
        sha = hashlib.sha256(open(f, 'rb').read()).hexdigest()
        ots = f'<a href="/forecasts/proofs/{name}.ots">.ots proof</a>' if os.path.exists(f + '.ots') else '<span class="muted">proof pending</span>'
        items += f'<li><span>{when}</span><a href="/forecasts/proofs/{name}">{labels.get(kind, kind)}</a>{ots}<code title="SHA-256">{sha[:16]}…</code></li>'
    more = f'<p class="muted small">{len(files) - 12} older versions are in the <a href="https://github.com/LennartWinnemuller/lennywinnemuller-site/tree/main/static/forecasts/proofs">public archive</a>.</p>' if len(files) > 12 else ''
    return f'<ul class="proofs">{items}</ul>{more}'


def how_to_read(fc):
    """Short explanation for new readers at the top of the forecast page."""
    text = str(fc.get('how_text') or '').strip()
    if not text:
        return ''
    terms = ''.join(f'<div><dt>{e(t["title"])}</dt><dd>{e(t["text"])}</dd></div>' for t in fc.get('how_terms') or [])
    terms = f'<dl class="how-terms">{terms}</dl>' if terms else ''
    return f'<div class="how-to-read"><h2>{e(fc.get("how_title") or "How to read this page")}</h2><p>{e(text)}</p>{terms}</div>'


def later_sections(rows, binary, done):
    """Resolved forecasts, calibration, ranges and scores per month/category: each section only appears once it has something to show."""
    out = ''
    if done:
        out += f'''
  <section>
    <div class="wrap">
      {sec_head('Resolved, misses included')}
      {forecast_table(done, True)}
    </div>
  </section>
'''
    blocks = []
    if any(r['o'] is not None for r in binary):
        blocks.append(f"<div>{sec_head('Calibration')}{calibration_chart(binary)}</div>")
    if any(r['type'] == 'range' for r in rows):
        blocks.append(f"<div>{sec_head('Range forecasts')}{range_table(rows)}</div>")
    if any(r['brier'] is not None for r in binary):
        month = lambda m: datetime.date.fromisoformat(m + '-01').strftime('%B %Y')
        blocks.append(f"<div>{sec_head('Score per month')}{group_table(binary, resolved_month, 'Month resolved', month, '')}</div>")
        blocks.append(f"<div>{sec_head('Score per category')}{group_table(binary, lambda r: str(r.get('category') or 'Other'), 'Category', str, '')}</div>")
    for i in range(0, len(blocks), 2):
        pair = blocks[i:i + 2]
        out += f'''
  <section>
    <div class="wrap{' two-text' if len(pair) == 2 else ''}">
      {''.join(pair)}
    </div>
  </section>
'''
    return out


def build_forecasts():
    fc = C['forecasts']
    rows = FORECASTS
    binary = [r for r in rows if r['type'] != 'range']
    open_rows = sorted([r for r in rows if r['outcome'] == 'open'], key=lambda r: (r['resolves'], r['id']))
    done = [r for r in rows if r['outcome'] != 'open']
    sc = forecast_scores(binary, interval=True)
    if sc['n_vs'] >= MIN_SKILL_N and sc['skill'] is not None:
        skill = f'<b>{fmt_num(sc["skill"], 2, True)}</b>Skill vs market<span>90% range {fmt_num(sc["lo"], 2, True)} to {fmt_num(sc["hi"], 2, True)} · n = {sc["n_vs"]}</span>'
    else:
        skill = f'<b class="pending">Too few yet</b>Skill vs market<span>Shown from {MIN_SKILL_N} scored forecasts · now {sc["n_vs"]}</span>'
    clv = [r for r in binary if r['clv'] is not None]
    clv_share = f'{sum(r["clv"] for r in clv) / len(clv) * 100:.0f}%' if clv else '–'
    misses = sum(1 for r in binary if r['hit'] is False) + sum(1 for r in rows if r['type'] == 'range' and r['hit'] is False)
    # Scores only show once there is something to score; until then the board says what is open.
    board = f'<div class="lead-stat">{skill}</div>'
    if sc['n']:
        board += f'<div><b>{fmt_num(sc["brier"])}</b>My Brier<span>Market {fmt_num(sc["market"])} · lower is better</span></div>'
    board += f'<div><b>{len(open_rows)} · {len(done)}</b>Open · resolved<span>{misses} misses, all still listed</span></div>'
    if clv:
        board += f'<div><b>{clv_share}</b>Positive CLV<span>Price moved my way after logging · n = {len(clv)}</span></div>'
    board_cls = 'scoreboard' + ('' if sc['n'] and clv else ' short')
    last = max([r['date'] for r in rows] + [str(r.get('resolved_on') or '') for r in rows if r.get('resolved_on')]) if rows else None
    head = f'''
  <section class="pagehead">
    <div class="wrap">
      <p class="kicker">{e(fc['eyebrow'])}</p>
      <h1>{e(fc['title'])}</h1>
      <p class="deck">{e(fc['intro'])}</p>
      {how_to_read(fc)}'''
    if not rows:
        # Before the first forecast: one clear start block instead of a row of empty sections.
        x = f' or on <a href="{e(S["x"])}" rel="noopener" target="_blank">X</a>' if S.get('x') else ''
        body = head + f'''
      <div class="start-block">
        <div>
          {f'<h2>{e(fc["start_title"])}</h2>' if str(fc.get('start_title') or '').strip() else ''}
          <p class="start-text">{e(fc.get('start_text') or '')}</p>
          <p class="muted small">Follow along by email{x}. <a href="#rules">Read the rules</a>.</p>
        </div>
      </div>
      {follow_box()}
    </div>
  </section>

'''
    else:
        body = head + f'''
      <div class="{board_cls}">{board}</div>
      <p class="muted small">{'Skill vs market above zero means my probabilities beat the market price at the time of the forecast; the 90% range shows how much of that could be luck.' if sc['n'] else 'Scores appear here as soon as the first question resolves.'} Last change to the log: {fmt_date(last)}. Data: <a href="/forecasts/log.json">JSON</a> · <a href="/forecasts/log.csv">CSV</a></p>
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head('Open forecasts')}
      {forecast_table(open_rows, False)}
    </div>
  </section>

{later_sections(rows, binary, done)}
  <section class="follow-sec">
    <div class="wrap">{follow_box()}</div>
  </section>

'''
    body += f'''
  <section id="rules">
    <div class="wrap">
      {sec_head(fc['rules_title'])}
      <p class="muted small">Published {fmt_date(fc['rules_date'])}. Any change to these rules is dated and announced here.</p>
      {rules_list(fc['rules'])}
    </div>
  </section>

  <section id="verify">
    <div class="wrap">
      {sec_head(fc['verify_title'])}
      <div class="body narrow-body">{md(fc['verify_text'])}</div>
      {proof_list()}
    </div>
  </section>

  {cta_band()}
'''
    dataset = {"@type": "Dataset", "@id": SITE + "/forecasts/#log", "name": "Public forecast log of Lennart Winnemuller",
               "description": fc['seo_description'], "url": SITE + "/forecasts/", "creator": {"@id": PERSON_ID},
               "license": "https://creativecommons.org/licenses/by/4.0/",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/forecasts/log.json"},
                                {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/forecasts/log.csv"}]}
    page('/forecasts/', fc['seo_title'], fc['seo_description'], body, active='/forecasts/', graph=[dataset, PERSON])
    # The raw log, so anyone can recompute the score.
    shutil.copy(os.path.join(HERE, 'content', 'forecasts', 'log.json'), os.path.join(OUT, 'forecasts', 'log.json'))
    import csv
    cols = ['id', 'type', 'date', 'question', 'category', 'probability', 'benchmark', 'benchmark_label', 'closing', 'low', 'high', 'unit',
            'resolves', 'resolution', 'outcome', 'actual', 'resolved_on', 'source', 'why']
    clean = lambda v: fmt_num(v, 4).replace('–', '').replace('−', '-')
    with open(os.path.join(OUT, 'forecasts', 'log.csv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(cols + ['brier', 'market_brier'])
        for r in sorted(rows, key=lambda r: (r['date'], r['id'])):
            src = {k: v for k, v in r.items() if k in cols}
            src['type'] = r['type']
            w.writerow([src.get(c) if src.get(c) is not None else '' for c in cols] + [clean(r['brier']), clean(r['mbrier'])])


FORECASTS = load_forecasts()

# ---------- portfolio log ----------

REVEAL_DAYS = 30


def load_portfolio():
    import importlib.util
    spec = importlib.util.spec_from_file_location('seal', os.path.join(HERE, 'tools', 'seal_decision.py'))
    seal = importlib.util.module_from_spec(spec); spec.loader.exec_module(seal)
    data = json.load(open(os.path.join(HERE, 'content', 'portfolio', 'portfolio.json'), encoding='utf-8'))
    for d in data.get('decisions', []):
        d['revealed'] = bool(str(d.get('reasoning') or '').strip())
        d['open_on'] = (datetime.date.fromisoformat(d['date']) + datetime.timedelta(days=REVEAL_DAYS)).isoformat()
        if d['revealed'] and d.get('sealed') and seal.fingerprint(d) != d['sealed']:
            raise SystemExit(f"Portfolio decision {d.get('id')} no longer matches its sealed fingerprint. Restore the original text.")
    return data


def index_series(returns):
    out, v = [100.0], 100.0
    for r in returns:
        v *= 1 + r / 100
        out.append(v)
    return out


def max_drawdown(series):
    peak, dd = series[0], 0.0
    for v in series:
        peak = max(peak, v)
        dd = min(dd, v / peak - 1)
    return dd


def volatility(returns):
    if len(returns) < 6:
        return None
    m = sum(returns) / len(returns)
    return (sum((r - m) ** 2 for r in returns) / (len(returns) - 1)) ** .5 * 12 ** .5


def pct(x, signed=True, digits=1):
    if x is None:
        return '–'
    return (f'{x:+.{digits}f}%' if signed else f'{x:.{digits}f}%').replace('-', '−')


def line_chart(labels, a, b, name_a, name_b):
    """Two lines on one axis, both indexed to 100, named at their ends."""
    W, H, L, R, T, B = 760, 320, 44, 150, 14, 34
    pw, ph = W - L - R, H - T - B
    lo, hi = min(a + b), max(a + b)
    pad = max((hi - lo) * .1, 2)
    lo, hi = lo - pad, hi + pad
    n = len(labels)
    x = lambda i: L + (i / (n - 1) if n > 1 else 0) * pw
    y = lambda v: T + (hi - v) / (hi - lo) * ph
    step = max(1, round((hi - lo) / 4 / 5) * 5) or 1
    grid, t = '', int(lo // step + 1) * step
    while t < hi:
        grid += f'<line x1="{L}" x2="{L + pw}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="cg"/><text x="{L - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{t:.0f}</text>'
        t += step
    every = max(1, n // 6)
    for i, lab in enumerate(labels):
        if i % every == 0 or (i == n - 1 and (n - 1) % every >= every / 2):
            grid += f'<text x="{x(i):.1f}" y="{H - 10}" text-anchor="middle">{e(lab)}</text>'
    def path(vals, cls, name):
        d = ' '.join(f'{"M" if i == 0 else "L"}{x(i):.1f},{y(v):.1f}' for i, v in enumerate(vals))
        pts = ''.join(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="7" class="hit-area"><title>{e(name)}, {e(labels[i])}: {v:.1f}</title></circle>' for i, v in enumerate(vals))
        return f'<path d="{d}" class="{cls}"/>{pts}'
    ya, yb = y(a[-1]), y(b[-1])
    if abs(ya - yb) < 16:
        ya, yb = (ya - 8, yb + 8) if ya <= yb else (ya + 8, yb - 8)
    ends = (f'<text x="{x(n - 1) + 8:.1f}" y="{ya + 4:.1f}" class="end-a">{e(name_a)} {a[-1]:.1f}</text>'
            f'<text x="{x(n - 1) + 8:.1f}" y="{yb + 4:.1f}" class="end-b">{e(name_b)} {b[-1]:.1f}</text>')
    return (f'<div class="chart-scroll"><svg class="linechart" viewBox="0 0 {W} {H}" role="img" aria-label="{e(name_a)} against {e(name_b)}, both starting at 100">'
            f'{grid}{path(b, "lb", name_b)}{path(a, "la", name_a)}{ends}</svg></div>')


def bar_chart(groups, name_a, name_b):
    """Grouped bars per year: my return next to the index, values on the bars."""
    W, H, L, R, T, B = 760, 320, 48, 10, 30, 40
    pw, ph = W - L - R, H - T - B
    vals = [v for _, a, b in groups for v in (a, b)]
    lo, hi = min(0, min(vals)), max(0, max(vals))
    step = 10 if hi - lo <= 60 else 20
    lo, hi = math.floor(lo / step) * step, math.ceil(hi / step) * step + (step if max(vals) % step > step * .7 else 0)
    y = lambda v: T + (hi - v) / (hi - lo) * ph
    grid, t = '', lo
    while t <= hi:
        grid += f'<line x1="{L}" x2="{L + pw}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="{"c0" if t == 0 else "cg"}"/><text x="{L - 8}" y="{y(t) + 4:.1f}" text-anchor="end">{t:+.0f}%</text>'.replace('+0%', '0%')
        t += step
    gw = pw / len(groups)
    bw = min(56, gw * .3)
    bars = ''
    for i, (label, a, b) in enumerate(groups):
        cx = L + gw * (i + .5)
        for j, (v, cls, nm) in enumerate([(a, 'ba', name_a), (b, 'bb', name_b)]):
            x0 = cx - bw - 2 + j * (bw + 4)
            top, bot = (y(v), y(0)) if v >= 0 else (y(0), y(v))
            ty = top - 6 if v >= 0 else bot + 14
            bars += (f'<rect x="{x0:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(bot - top, 1):.1f}" class="{cls}"><title>{e(nm)}, {e(label)}: {pct(v)}</title></rect>'
                     f'<text x="{x0 + bw / 2:.1f}" y="{ty:.1f}" text-anchor="middle" class="bv">{pct(v)}</text>')
        bars += f'<text x="{cx:.1f}" y="{H - 14}" text-anchor="middle" class="caxis">{e(label)}</text>'
    legend = (f'<p class="legend"><span class="key ka"></span>{e(name_a)}<span class="key kb"></span>{e(name_b)}</p>')
    return legend + (f'<div class="chart-scroll"><svg class="barchart" viewBox="0 0 {W} {H}" role="img" aria-label="Yearly return of {e(name_a)} against {e(name_b)}">'
                     f'{grid}{bars}</svg></div>')


def portfolio_view(pf, cur, bname):
    """Scoreboard, chart and earlier years for one currency (keys like portfolio_usd / benchmark_usd)."""
    k = cur.lower()
    months = sorted(pf.get('months', []), key=lambda m: m['month'])
    mine = [float(m['portfolio_' + k]) for m in months]
    bench = [float(m['benchmark_' + k]) for m in months]
    a, b = index_series(mine), index_series(bench)
    if months:
        tot_a, tot_b = (a[-1] - 100), (b[-1] - 100)
        dd_a, dd_b = max_drawdown(a) * 100, max_drawdown(b) * 100
        va, vb = volatility(mine), volatility(bench)
        board = (f'<div class="lead-stat"><b class="{"up" if tot_a >= 0 else "down"}">{pct(tot_a)}</b>My return since {fmt_date(pf["start"])}<span>{e(bname)} {pct(tot_b)} · {len(months)} months · {cur}</span></div>'
                 f'<div><b>{pct(tot_a - tot_b)}</b>Difference<span>Percentage points against the index</span></div>'
                 f'<div><b>{pct(dd_a)}</b>Biggest fall<span>Index {pct(dd_b)}</span></div>'
                 f'<div><b>{pct(va, False)}</b>Volatility<span>Index {pct(vb, False)} · per year' + ('' if va is not None else ', from 6 months') + '</span></div>')
        labels = ['Start'] + [datetime.date.fromisoformat(m['month'] + '-01').strftime('%b %Y') for m in months]
        chart = line_chart(labels, a, b, 'My portfolio', bname.split(' (')[0])
        mrows = ''.join(f'<tr><th scope="row">{datetime.date.fromisoformat(m["month"] + "-01").strftime("%B %Y")}</th><td class="num">{pct(mine[i])}</td><td class="num">{pct(bench[i])}</td><td class="num">{a[i + 1]:.1f}</td><td class="num">{b[i + 1]:.1f}</td></tr>' for i, m in enumerate(months))
        chart += (f'<details class="modules"><summary>Show as table</summary><div class="table-scroll"><table class="log narrow-table"><thead><tr><th scope="col">Month</th><th scope="col" class="num">My return</th>'
                  f'<th scope="col" class="num">{e(bname)}</th><th scope="col" class="num">My index</th><th scope="col" class="num">Index</th></tr></thead><tbody>{mrows}</tbody></table></div></details>')
    else:
        hist = pf.get('history', [])
        board = ''
        if hist:
            ca = (math.prod(1 + float(h['portfolio_' + k]) / 100 for h in hist) - 1) * 100
            cb = (math.prod(1 + float(h['benchmark_' + k]) / 100 for h in hist) - 1) * 100
            last = hist[-1].get('label') or hist[-1]['year']
            since = f'Since 1 Jan {hist[0]["year"]}' + (f', to {last.split("to ", 1)[1].rstrip(")")} {hist[-1]["year"]}' if 'to ' in last else '')
            board += f'<div class="lead-stat"><b class="{"up" if ca >= 0 else "down"}">{pct(ca)}</b>{e(since)}<span>{e(bname)} {pct(cb)} · {cur} · compounded</span></div>'
            for h in reversed(hist):
                board += f'<div><b>{pct(float(h["portfolio_" + k]))}</b>{e(h.get("label") or h["year"])}<span>Index {pct(float(h["benchmark_" + k]))}</span></div>'
            board += f'<div><b>{pct(ca - cb)}</b>Difference<span>Percentage points since 1 Jan {hist[0]["year"]}</span></div>'
        if not hist:
            board = f'<div class="lead-stat"><b class="pending">Soon</b>My return<span>Against the {e(bname)} · {cur}</span></div>'
        groups = [(h.get('label') or h['year'], float(h['portfolio_' + k]), float(h['benchmark_' + k])) for h in hist]
        chart = bar_chart(groups, 'My portfolio', bname.split(' (')[0]) if groups else ''
    history = ''
    hist = pf.get('history', [])
    if hist:
        hrows = ''.join(f'<tr><th scope="row">{e(h.get("label") or h["year"])}</th><td class="num">{pct(float(h["portfolio_" + k]))}</td><td class="num">{pct(float(h["benchmark_" + k]))}</td><td class="num">{pct(float(h["portfolio_" + k]) - float(h["benchmark_" + k]))}</td></tr>' for h in hist)
        history = (f'<div class="table-scroll"><table class="log narrow-table"><thead><tr><th scope="col">Year</th><th scope="col" class="num">My portfolio</th>'
                   f'<th scope="col" class="num">{e(bname)}</th><th scope="col" class="num">Difference</th></tr></thead><tbody>{hrows}</tbody></table></div>'
                   f'<p class="muted small">In {cur}. {e(pf.get("history_note"))}' + (' The S&amp;P 500 is converted to euro at the ECB exchange rate at each year-end.' if k == 'eur' else '') + '</p>')
    return f'<div class="scoreboard">{board}</div>', chart, history


def more_section(pc):
    """Where to go next: articles, X, an intro call."""
    links = pc.get('more_links') or []
    if not links:
        return ''
    cols = ''
    for l in links:
        href = l.get('link') or S['cta_link']
        ext = ' rel="noopener" target="_blank"' if href.startswith('http') else ''
        cols += f'<div class="col"><h3>{e(l["title"])}</h3><p>{e(l["text"])}</p><p><a class="textlink" href="{e(href)}"{ext}>{e(l["button"])} →</a></p></div>'
    return f'''
  <section id="more">
    <div class="wrap">
      {sec_head(pc.get('more_title') or 'More')}
      <p class="deck small">{e(pc.get('more_text'))}</p>
      <div class="cols-ruled n{min(len(links), 4)}">{cols}</div>
    </div>
  </section>
'''


def build_portfolio():
    pc, pf = C['portfolio'], PORTFOLIO
    bname = pf.get('benchmark_name') or 'S&P 500 (total return)'
    currencies = pf.get('currencies') or ['USD']
    views = {c: portfolio_view(pf, c, bname) for c in currencies}
    def per_cur(i):
        return ''.join(f'<div class="cur-view" data-cur="{c}"' + ('' if j == 0 else ' hidden') + f'>{views[c][i]}</div>' for j, c in enumerate(currencies))
    toggle = ''
    if len(currencies) > 1:
        btns = ''.join(f'<button type="button" data-cur="{c}" aria-pressed="{"true" if j == 0 else "false"}">{c}</button>' for j, c in enumerate(currencies))
        toggle = (f'<div class="cur-toggle" role="group" aria-label="Currency">{btns}</div>'
                  '<script>document.querySelectorAll(".cur-toggle button").forEach(function(b){b.addEventListener("click",function(){var c=b.dataset.cur;'
                  'document.querySelectorAll(".cur-toggle button").forEach(function(x){x.setAttribute("aria-pressed",x.dataset.cur===c)});'
                  'document.querySelectorAll(".cur-view").forEach(function(v){v.hidden=v.dataset.cur!==c})})});</script>')
    board, chart, history = per_cur(0), per_cur(1), (per_cur(2) if views[currencies[0]][2] else '')
    # Positions: the latest snapshot that is at least 30 days old.
    today = datetime.date.today()
    snaps = sorted([s for s in pf.get('positions', []) if datetime.date.fromisoformat(s['as_of']) <= today - datetime.timedelta(days=REVEAL_DAYS)], key=lambda s: s['as_of'])
    if snaps:
        s = snaps[-1]
        hold = sorted(s['holdings'], key=lambda h: -float(h['weight']))
        prow = ''.join(f'<tr><th scope="row">{e(h["name"])}' + (f' <span class="muted">{e(h.get("ticker"))}</span>' if h.get('ticker') else '') + f'</th><td>{e(h.get("sector"))}</td><td class="num">{float(h["weight"]):.1f}%</td></tr>' for h in hold)
        positions = (f'<p class="muted small">As of {fmt_date(s["as_of"])}, shown with a {REVEAL_DAYS}-day delay.</p><div class="table-scroll"><table class="log narrow-table">'
                     f'<thead><tr><th scope="col">Holding</th><th scope="col">Sector</th><th scope="col" class="num">Weight</th></tr></thead><tbody>{prow}</tbody></table></div>')
    else:
        positions = f'<p class="muted">Positions appear here as weights in percent, always with a {REVEAL_DAYS}-day delay.</p>'
    # Decision log, newest first.
    items = ''
    for d in sorted(pf.get('decisions', []), key=lambda d: (d['date'], d.get('id', '')), reverse=True):
        stamp = f'<p class="date"><time datetime="{e(d["date"])}">{fmt_date(d["date"])}</time></p>'
        fp = f'<code title="SHA-256 fingerprint">{e(str(d.get("sealed") or "")[:16])}…</code>' if d.get('sealed') else ''
        if not d['revealed']:
            items += f'<li class="sealed">{stamp}<h3>Sealed decision</h3><p class="muted">Logged and fingerprinted on the day. The reasoning opens on {fmt_date(d["open_on"])}. {fp}</p></li>'
            continue
        wb, wa = d.get('weight_before'), d.get('weight_after')
        weights = f' · weight {float(wb):.1f}% → {float(wa):.1f}%' if wb not in (None, '') and wa not in (None, '') else ''
        scen = ''.join(f'<li><b>{e(sc.get("name"))} · {float(sc.get("probability", 0)):.0f}%</b> {e(sc.get("text"))}</li>' for sc in d.get('scenarios', []))
        review = f'<div class="review"><b>What happened</b>{md(d["review"])}</div>' if str(d.get('review') or '').strip() else ''
        check = f'<p class="muted small">Fingerprint {fp} matches the sealed version <span class="hit">✓</span></p>' if d.get('sealed') else ''
        items += (f'<li>{stamp}<h3>{e(d.get("action"))} {e(d.get("company"))}' + (f' <span class="muted">{e(d.get("ticker"))}</span>' if d.get('ticker') else '') + f'</h3>'
                  f'<p class="muted small">{e(d.get("action"))}{weights}</p><div class="body">{md(d["reasoning"])}</div>'
                  + (f'<ul class="scenarios">{scen}</ul>' if scen else '') + f'{review}{check}</li>')
    decisions = f'<ol class="decisions">{items}</ol>' if items else '<p class="muted">Every buy and sell appears here: sealed on the day, with the reasoning and scenarios after 30 days.</p>'
    body = f'''
  <section class="pagehead">
    <div class="wrap">
      <p class="kicker">{e(pc['eyebrow'])}</p>
      <h1>{e(pc['title'])}</h1>
      <p class="deck">{e(pc['intro'])}</p>
      {toggle}
      <div class="scoreboard-wrap">{board}</div>
      <p class="muted small">Time-weighted returns in percent, dividends included for the index. A long-term portfolio is judged over three to five years. Data: <a href="/portfolio/portfolio.json">JSON</a></p>
    </div>
  </section>

  <section>
    <div class="wrap">
      {sec_head(pc.get('chart_title') or 'Against the index')}
      {chart}
    </div>
  </section>
''' + (f'''
  <section>
    <div class="wrap">
      {sec_head('The numbers')}
      {history}
    </div>
  </section>
''' if history else '') + f'''
{more_section(pc)}
  <section id="rules">
    <div class="wrap">
      {sec_head(pc['rules_title'])}
      <p class="muted small">Published {fmt_date(pc['rules_date'])}. Timestamped together with the <a href="/forecasts/#verify">forecast log</a>.</p>
      {numbered(pc['rules'], 'numbered two-up')}
    </div>
  </section>

  {cta_band()}
'''
    page('/portfolio/', pc['seo_title'], pc['seo_description'], body, active='/portfolio/', graph=[PERSON])
    public = {k: v for k, v in pf.items()}
    public['decisions'] = [{k: v for k, v in d.items() if k not in ('revealed', 'open_on')} for d in pf.get('decisions', [])]
    public['positions'] = []
    public['decisions'] = []
    json.dump(public, open(os.path.join(OUT, 'portfolio', 'portfolio.json'), 'w', encoding='utf-8'), indent=2, ensure_ascii=False)


PORTFOLIO = load_portfolio()


def build_feed():
    items = ''.join(f'''
    <item>
      <title>{e(p['title'])}</title>
      <link>{SITE}{p['path']}</link>
      <guid>{SITE}{p['path']}</guid>
      <pubDate>{datetime.datetime.combine(datetime.date.fromisoformat(p['date']), datetime.time(9)).strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate>
      <description>{e(p['description'])}</description>
    </item>''' for p in POSTS[:20])
    feed = f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Market updates by Lennart Winnemuller</title>
    <link>{SITE}/updates/</link>
    <description>{e(C['updates']['intro'])}</description>
    <language>en</language>{items}
  </channel>
</rss>
'''
    open(os.path.join(OUT, 'updates', 'feed.xml'), 'w', encoding='utf-8').write(feed)


def build_404():
    page('/404/', 'Page not found | Lennart Winnemuller', 'This page does not exist.',
         '<section class="pagehead"><div class="wrap narrow"><h1>Page not found</h1><p class="deck">This page doesn\'t exist. Go to the <a href="/">homepage</a> or read about <a href="/mentorship/">mentorship</a>.</p></div></section>')
    shutil.move(os.path.join(OUT, '404', 'index.html'), os.path.join(OUT, '404.html'))
    os.rmdir(os.path.join(OUT, '404'))


def build_privacy():
    ns = {}
    exec(open(os.path.join(HERE, 'pages', 'privacy.py'), encoding='utf-8').read(), {'ns': ns})
    page(**ns['PAGE'])


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    for f in ['styles.css', 'favicon.svg', 'robots.txt', '_redirects']:
        shutil.copy(os.path.join(HERE, f), OUT)
    # llms.txt: the hand-written summary, with the list of market updates kept up to date automatically.
    llms = open(os.path.join(HERE, 'llms.txt'), encoding='utf-8').read()
    listing = ''.join(f"- [{p['title']}]({SITE}{p['path']}) ({p['date']}): {p['description']}\n" for p in POSTS)
    llms = llms.replace('{{UPDATES}}\n', listing)
    open(os.path.join(OUT, 'llms.txt'), 'w', encoding='utf-8').write(llms)
    with open(os.path.join(OUT, '_redirects'), 'a', encoding='utf-8') as r:
        for p in POSTS:
            if p['old_path']:
                r.write(f"\n{p['old_path']}  {p['path']}  301")
    shutil.copytree(os.path.join(HERE, 'admin'), os.path.join(OUT, 'admin'))
    shutil.copytree(os.path.join(HERE, 'static'), OUT, dirs_exist_ok=True)
    build_home(); build_about(); build_updates(); build_program(); build_mentorship(); build_forecasts(); build_portfolio(); build_privacy(); build_404()
    for p in POSTS:
        build_post(p)
    build_feed()
    paths = ['/', '/about/', '/updates/', '/forecasts/', '/portfolio/', '/mentorship/', '/program/', '/privacy/'] + [p['path'] for p in POSTS]
    dates = {p['path']: p['date'] for p in POSTS}
    if POSTS:
        dates['/updates/'] = dates['/'] = POSTS[0]['date']
        dates.update({p['path']: p['updated'] for p in POSTS})
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm += ''.join(f'  <url><loc>{SITE}{p}</loc>' + (f'<lastmod>{dates[p]}</lastmod>' if p in dates else '') + '</url>\n' for p in paths)
    sm += '</urlset>\n'
    open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write(sm)
    print('built', len(paths), 'pages')


if __name__ == '__main__':
    main()
