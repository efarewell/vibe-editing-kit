#!/usr/bin/env python3
"""Read transcribe_short.py's output and emit one verbatim sentence per line."""
import re, sys

text = open(sys.argv[1]).read()
chunks = re.findall(r'\[[\d.]+-[\d.]+\]\s*(.*)', text)
full = ' '.join(c.strip() for c in chunks)
sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z])', full.strip())
out = [s.strip() for s in sentences if s.strip()]
print('\n'.join(out))
