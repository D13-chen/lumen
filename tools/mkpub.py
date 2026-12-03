"""calibration/round2-threejs.html -> published/round2-threejs.html (the artifact adds doctype/head/body itself; this strips the wrapper lines only).
usage: python -X utf8 tools/mkpub.py"""
s = open('calibration/round2-threejs.html', encoding='utf-8', newline='').read()
drop = {'<!doctype html>', '<html lang="zh-Hant">', '<head>', '<meta charset="utf-8">', '<meta name="viewport" content="width=device-width,initial-scale=1">', '</head>', '<body>', '</body>', '</html>'}
L = s.split('\r\n'); out = [l for l in L if l not in drop]; assert len(L) - len(out) == 9, len(L) - len(out)
open('published/round2-threejs.html', 'w', encoding='utf-8', newline='').write('\r\n'.join(out).rstrip('\r\n') + '\r\n'); print('lines', len(out))
