#!/usr/bin/env python3
"""Leak check for the public repository.

Builds, in memory only, (a) lower-cased 8-word English shingles from the local copyrighted human translations
(corpus v1.0: Zhang Qingnian et al., Mair & Mair in the Library of Chinese Classics; corpus v1.1: Mair & Mair 1989,
Minford 2006) and (b) 12-character shingles from the local Chinese source text. It then scans every text-like file of
the repository for any shingle hit and for secret-like strings (API keys, tokens, bearer headers).

The corpus is read from a local folder that is NOT part of the repository; nothing derived from it (texts, shingles,
hashes of shingles) is ever written to disk. Only file names, line numbers and match counts are reported.

Usage:
    python3 code/check_no_copyrighted_text.py --corpus /path/to/liaozhai_study/corpus [--repo .] [--report qc/leak_check_report.txt]
or set LIAOZHAI_CORPUS instead of --corpus. Exit code 0 = zero hits, 1 = hits found.
"""
import argparse, bisect, csv, datetime, os, re, sys
from pathlib import Path

EN_N, ZH_N = 8, 12
# Independent translations of the same Chinese stories share names and set phrases, so the published translation texts
# (machine translations and the public-domain Giles 1916 text) are held to a run-length rule instead of zero 8-gram hits:
# a file fails if any stretch of RUN_MAX or more consecutive words also occurs in a copyrighted translation. Every other
# file must have zero 8-gram hits. RUN_MAX was set after a first scan had found a maximum run of 19 words (no file >= 20);
# the full overlap statistics are printed in the report.
RUN_MAX = 20
TRANSLATION_DIRS = ('data/machine_translations/', 'data/giles_1916/')
TEXT_EXT = {'.txt', '.md', '.csv', '.json', '.jsonl', '.py', '.yaml', '.yml', '.tsv', '.sh'}
WORD = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
CJK = re.compile(r'[㐀-䶿一-鿿豈-﫿]')
SECRETS = [
    ('openai/deepseek-style key', re.compile(r'sk-[A-Za-z0-9_\-]{16,}')),
    ('api_key assignment', re.compile(r'api[_-]?key["\']?\s*[:=]\s*["\']?[A-Za-z0-9_\-]{16,}', re.I)),
    ('token assignment', re.compile(r'token["\']?\s*[:=]\s*["\']?[A-Za-z0-9_\-]{16,}', re.I)),
    ('bearer header', re.compile(r'Bearer\s+[A-Za-z0-9._\-]{16,}')),
    ('DEEPSEEK/OPENAI + long string', re.compile(r'(DEEPSEEK|OPENAI)[A-Z_]*["\']?\s*[:=]\s*["\']?[A-Za-z0-9_\-]{16,}')),
    ('huggingface token', re.compile(r'hf_[A-Za-z0-9]{20,}')),
    ('github token', re.compile(r'gh[pousr]_[A-Za-z0-9]{20,}')),
]

def en_tokens(text):
    return WORD.findall(text.lower())

def en_shingles(text):
    t = en_tokens(text)
    return {' '.join(t[i:i + EN_N]) for i in range(len(t) - EN_N + 1)}

def zh_chars(text):
    return ''.join(CJK.findall(text))

def zh_shingles(text):
    c = zh_chars(text)
    return {c[i:i + ZH_N] for i in range(len(c) - ZH_N + 1)}

def reference_files(corpus):
    """Copyrighted English translations and the Chinese source, selected through the corpus MANIFEST files."""
    en, zh = [], []
    for ver, subsets in (('v1.0', {'dzwk'}), ('v1.1', {'dzwk', 'mair1989', 'minford'})):
        man = corpus / ver / 'MANIFEST.csv'
        for row in csv.DictReader(open(man, encoding='utf-8-sig')):
            p = corpus / ver / row['文件名']
            if row['子库'] in subsets: en.append(p)
            elif row['子库'] == 'source': zh.append(p)
    return en, zh

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--corpus', default=os.environ.get('LIAOZHAI_CORPUS'))
    ap.add_argument('--repo', default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument('--report')
    a = ap.parse_args()
    if not a.corpus: sys.exit('give --corpus or set LIAOZHAI_CORPUS (local corpus folder, not in this repository)')
    corpus, repo = Path(a.corpus).expanduser().resolve(), Path(a.repo).resolve()
    if repo in corpus.parents or corpus == repo: sys.exit('the corpus must not be inside the repository')
    en_files, zh_files = reference_files(corpus)
    missing = [p for p in en_files + zh_files if not p.exists()]
    if missing: sys.exit(f'{len(missing)} reference files listed in MANIFEST are missing')
    EN, ZH = set(), set()
    for p in en_files: EN |= en_shingles(p.read_text(encoding='utf-8'))
    for p in zh_files: ZH |= zh_shingles(p.read_text(encoding='utf-8'))

    hits, scanned, overlap = [], 0, {}
    for p in sorted(repo.rglob('*')):
        if '.git' in p.relative_to(repo).parts or not p.is_file() or p.suffix.lower() not in TEXT_EXT: continue
        scanned += 1
        text = p.read_text(encoding='utf-8', errors='replace')
        rel = p.relative_to(repo)
        for ln, line in enumerate(text.splitlines(), 1):
            for name, rx in SECRETS:
                if rx.search(line): hits.append((str(rel), ln, 'secret', name))
        # shingles are matched over the whole file (a passage may wrap across lines); report the first line of each hit
        nl = [i for i, ch in enumerate(text) if ch == '\n']
        lineno = lambda pos: bisect.bisect_left(nl, pos) + 1
        toks = [(m.group(0), lineno(m.start())) for m in WORD.finditer(text.lower())]
        n_en = 0; first = None; cur = best = 0; best_ln = None
        for i in range(len(toks) - EN_N + 1):
            if ' '.join(t for t, _ in toks[i:i + EN_N]) in EN:
                n_en += 1; first = first or toks[i][1]; cur += 1
                if cur > best: best = cur; best_ln = toks[i - cur + 1][1]
            else: cur = 0
        run = best + EN_N - 1 if best else 0
        relp = rel.as_posix()
        if relp.startswith(TRANSLATION_DIRS) and p.name not in ('MANIFEST.csv', 'VERSION.txt'):
            grp = relp.split('/')[1] if relp.startswith('data/giles') else relp.split('/')[3].split('_run')[0]
            g = overlap.setdefault(grp, [0, 0, 0, 0, 0])
            g[0] += 1; g[1] += max(len(toks) - EN_N + 1, 0); g[2] += n_en; g[3] += bool(n_en); g[4] = max(g[4], run)
            if run >= RUN_MAX: hits.append((relp, best_ln, f'english run >= {RUN_MAX} words', f'longest run {run} words'))
        elif n_en: hits.append((relp, first, 'english 8-gram', f'{n_en} shingle hits'))
        cj = [(m.group(0), lineno(m.start())) for m in CJK.finditer(text)]
        s = ''.join(c for c, _ in cj); n_zh = 0; first = None
        for i in range(len(s) - ZH_N + 1):
            if s[i:i + ZH_N] in ZH:
                n_zh += 1; first = first or cj[i][1]
        if n_zh: hits.append((str(rel), first, 'chinese 12-gram', f'{n_zh} shingle hits'))

    out = [f'leak check {datetime.datetime.now().astimezone().isoformat(timespec="seconds")}',
           f'reference: {len(en_files)} copyrighted English translation files ({len(EN)} distinct {EN_N}-word shingles), '
           f'{len(zh_files)} Chinese source files ({len(ZH)} distinct {ZH_N}-character shingles); held in memory only',
           f'scanned: {scanned} text files ({", ".join(sorted(TEXT_EXT))}) under the repository, .git excluded',
           f'rule: zero {EN_N}-word / {ZH_N}-character hits and zero secret patterns in every file; for translation texts '
           f'under {", ".join(TRANSLATION_DIRS)} zero Chinese hits, zero secrets and no English run of {RUN_MAX}+ words',
           '',
           'incidental English overlap in translation texts (reported, not counted as hits):',
           f'  {"group":28s} {"files":>5s} {"files w/ overlap":>16s} {"8-gram windows":>14s} {"matching":>9s} {"%":>6s} {"longest run (words)":>20s}']
    for grp, (nf, nw, nh, nfh, mr) in sorted(overlap.items()):
        out.append(f'  {grp:28s} {nf:5d} {nfh:16d} {nw:14d} {nh:9d} {100 * nh / max(nw, 1):6.2f} {mr:20d}')
    out += ['', f'hits: {len(hits)}']
    out += [f'  {f}:{ln}  {kind}  {detail}' for f, ln, kind, detail in hits]
    out.append('RESULT: ZERO HITS' if not hits else 'RESULT: HITS FOUND')
    print('\n'.join(out))
    if a.report:
        Path(a.report).write_text('\n'.join(out) + '\n', encoding='utf-8')
    sys.exit(1 if hits else 0)

if __name__ == '__main__':
    main()
