"""Prints the part of an article that the timestamps cover: title, date, summary and the text itself.

Layout, styling, the list/cover image, the URL and other settings are left out, so a redesign,
a new picture or a domain move does not count as a new version of the article.
Usage: python3 tools/article_text.py content/updates/<file>.md
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from mdlite import parse_front_matter  # noqa: E402


def article_text(path):
    meta, body = parse_front_matter(open(path, encoding='utf-8').read())
    lines = [line.rstrip() for line in body.replace('\r\n', '\n').strip().split('\n')]
    head = [f"title: {str(meta.get('title', '')).strip()}",
            f"date: {str(meta.get('date', '')).strip()[:10]}",
            f"description: {str(meta.get('description', '')).strip()}"]
    return '\n'.join(head) + '\n\n' + '\n'.join(lines) + '\n'


if __name__ == '__main__':
    sys.stdout.write(article_text(sys.argv[1]))
