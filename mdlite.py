"""Small Markdown and front-matter reader, so the Netlify build needs no extra packages."""
import html, re


def parse_front_matter(text):
    """Reads simple YAML front matter as written by Decap CMS (strings, dates, folded blocks)."""
    _, fm, body = text.split('---', 2)
    data, lines, i = {}, fm.strip('\n').split('\n'), 0
    while i < len(lines):
        line = lines[i]
        i += 1
        m = re.match(r'^([A-Za-z_][\w-]*):\s?(.*)$', line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in ('>', '>-', '|', '|-', '>+', '|+'):
            block = []
            while i < len(lines) and (lines[i].startswith(' ') or not lines[i].strip()):
                block.append(lines[i].strip())
                i += 1
            val = ('\n' if val.startswith('|') else ' ').join(block).strip()
        else:
            # A plain or quoted value may continue on indented lines (Decap folds long text that way).
            while i < len(lines) and lines[i].startswith(' ') and lines[i].strip():
                val += ' ' + lines[i].strip()
                i += 1
        if len(val) >= 2 and val[0] == val[-1] == "'":
            val = val[1:-1].replace("''", "'")
        elif len(val) >= 2 and val[0] == val[-1] == '"':
            val = val[1:-1].encode().decode('unicode_escape') if '\\' in val else val[1:-1]
        data[key] = val
    return data, body


ESC = {'*': '\x01', '_': '\x02', '[': '\x03', ']': '\x04'}


def _inline(t):
    # A backslash before * _ [ ] shows the character itself instead of formatting.
    t = re.sub(r'\\([*_\[\]])', lambda m: ESC[m.group(1)], t)
    t = html.escape(t, quote=False)
    # ![alt](src "no caption"): the description stays as alt text but is not shown under the picture.
    t = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\s+"no caption"\)', r'<img src="\2" alt="\1" data-caption="off">', t)
    t = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', r'<img src="\2" alt="\1">', t)
    t = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', r'<a href="\2">\1</a>', t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'__(.+?)__', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', t)
    t = re.sub(r'(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])', r'<em>\1</em>', t)
    for ch, mark in ESC.items():
        t = t.replace(mark, ch)
    return t


YOUTUBE = re.compile(r'^<?https?://(?:www\.|m\.)?(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]{11})\S*?>?$')


def video(video_id):
    return (f'<figure class="figure video"><div class="embed"><iframe src="https://www.youtube-nocookie.com/embed/{video_id}" '
            'title="YouTube video" loading="lazy" allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture" '
            'allowfullscreen></iframe></div></figure>')


def markdown(text):
    out, para, lst, quote, tbl = [], [], None, [], []

    def flush():
        nonlocal para, lst, quote, tbl
        if tbl:
            # A Markdown table: header row, a |---| divider row, then body rows.
            rows = [[c.strip() for c in r.strip().strip('|').split('|')] for r in tbl]
            head, body = rows[0], [r for r in rows[1:] if not all(re.match(r'^:?-{3,}:?$', c) for c in r)]
            num = lambda c: ' class="num"' if re.match(r'^[-+−~]?[\d$][\d.,%x×$ ]*%?$', c) else ''
            html = '<div class="table-wrap"><table class="prose-table"><thead><tr>' + ''.join(f'<th>{_inline(c)}</th>' for c in head) + '</tr></thead><tbody>'
            html += ''.join('<tr>' + ''.join(f'<td{num(c)}>{_inline(c)}</td>' for c in r) + '</tr>' for r in body)
            out.append(html + '</tbody></table></div>')
            tbl = []
        if para:
            # A line ending in a backslash (how the editor writes Shift+Enter) is a line break.
            text = ' '.join(x[:-1].rstrip() + '\x00' if x.endswith('\\') else x for x in para)
            out.append('<p>' + _inline(text).replace('\x00 ', '<br>').replace('\x00', '<br>') + '</p>')
            para = []
        if lst:
            tag, items, start = lst
            attr = f' start="{start}"' if tag == 'ol' and start != 1 else ''
            out.append(f'<{tag}{attr}>' + ''.join(f'<li>{_inline(x)}</li>' for x in items) + f'</{tag}>')
            lst = None
        if quote:
            out.append('<blockquote><p>' + _inline(' '.join(quote)) + '</p></blockquote>')
            quote = []

    for raw in text.replace('\r\n', '\n').split('\n'):
        line = raw.rstrip()
        s = line.strip()
        if not s:
            # A blank line between list items keeps the list going (Decap writes loose lists).
            if not lst:
                flush()
            continue
        h = re.match(r'^(#{1,6})\s+(.*)$', s)
        ul = re.match(r'^[-*+]\s+(.*)$', s)
        ol = re.match(r'^(\d+)[.)]\s+(.*)$', s)
        yt = YOUTUBE.match(s)
        if s.startswith('|') and s.endswith('|'):
            if not tbl:
                flush()
            tbl.append(s)
            continue
        if tbl:
            flush()
        if re.match(r'^(-{3,}|\*{3,}|_{3,})$', s):
            # A line of three or more dashes is a divider.
            flush()
            out.append('<hr>')
        elif yt and not para:
            # A YouTube link on a line of its own becomes an embedded video.
            flush()
            out.append(video(yt.group(1)))
        elif h:
            flush()
            n = len(h.group(1))
            out.append(f'<h{n}>{_inline(h.group(2).strip())}</h{n}>')
        elif ul or ol:
            tag = 'ul' if ul else 'ol'
            if para or quote or (lst and lst[0] != tag):
                flush()
            if not lst:
                lst = (tag, [], int(ol.group(1)) if ol else 1)
            lst[1].append(ul.group(1) if ul else ol.group(2))
        elif s.startswith('>'):
            if para or lst:
                flush()
            quote.append(s.lstrip('>').strip())
        elif lst and raw.startswith((' ', '\t')):
            lst[1][-1] += ' ' + s
        else:
            if lst or quote:
                flush()
            para.append(s)
    flush()
    return '\n'.join(out)
