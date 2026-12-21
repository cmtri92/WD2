"""Inline the generated art (src/assets.js) into src/index.src.html -> index.html (single self-contained file)."""
import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
src = open(os.path.join(ROOT, 'src', 'index.src.html'), encoding='utf-8').read()
assets = open(os.path.join(ROOT, 'src', 'assets.js'), encoding='utf-8').read()
assert '/*ASSETS*/' in src
open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(src.replace('/*ASSETS*/', assets))
print('index.html', os.path.getsize(os.path.join(ROOT, 'index.html'))//1024, 'KB')
