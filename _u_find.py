# -*- coding: utf-8 -*-
# 引文定位辅助：把候选片段在 extracts 文件里定位，输出原文精确子串
import io, os, re, sys, difflib

ROOT = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(ROOT, 'extracts')

def norm(s):
    # 只保留汉字/字母/数字，去掉标点空白，用于容错定位
    return ''.join(ch for ch in s if ('\u4e00' <= ch <= '\u9fff') or ch.isalnum())

def load(fn):
    with io.open(os.path.join(EX, fn), 'r', encoding='utf-8') as f:
        return f.read()

def locate(fn, cand, span=160):
    t = load(fn)
    nc = norm(cand)
    # 逐窗口：先尝试候选全文规范化匹配
    idx = t.find(cand)
    if idx >= 0:
        return ('EXACT', t[max(0,idx-span):idx+len(cand)+span])
    # 规范化匹配 + 位置映射
    pos = []
    buf = []
    for i, ch in enumerate(t):
        if ('\u4e00' <= ch <= '\u9fff') or ch.isalnum():
            buf.append(ch); pos.append(i)
    nt = ''.join(buf)
    j = nt.find(nc)
    if j >= 0:
        s = pos[j]; e = pos[j+len(nc)-1]+1
        return ('NORM', t[max(0,s-span):e+span])
    # 最长公共子串
    sm = difflib.SequenceMatcher(None, nc, nt, autojunk=False)
    m = sm.find_longest_match(0, len(nc), 0, len(nt))
    if m.size >= 6:
        s = pos[m.b]; e = pos[m.b+m.size-1]+1
        return ('FUZZY(%d)' % m.size, t[max(0,s-span):e+span])
    return ('MISS', '')

PAIRS = []

def main():
    fn = sys.argv[1]
    cand = sys.argv[2]
    kind, ctx = locate(fn, cand)
    print(kind)
    print('---')
    print(ctx)

if __name__ == '__main__':
    main()
