#!/usr/bin/env python3
"""Prints the fingerprint (SHA-256) of a portfolio decision, for sealing it on the day it is made.

Usage: python3 tools/seal_decision.py decision.json
The file holds one decision with the fields date, action, company, ticker, weight_before, weight_after,
reasoning and scenarios. Put only {"id", "date", "sealed": <fingerprint>} in content/portfolio/portfolio.json
on the day; add the full fields after 30 days. The build checks they still match the fingerprint.
"""
import hashlib, json, sys

SEALED_FIELDS = ['date', 'action', 'company', 'ticker', 'weight_before', 'weight_after', 'reasoning', 'scenarios']


def fingerprint(d):
    canon = json.dumps({k: d.get(k) for k in SEALED_FIELDS}, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(canon.encode('utf-8')).hexdigest()


if __name__ == '__main__':
    print(fingerprint(json.load(open(sys.argv[1], encoding='utf-8'))))
