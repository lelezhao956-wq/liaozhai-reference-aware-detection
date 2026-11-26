"""④ 文化专有项人工编码模板（cases/CSI_coding_<条目>.md）与 gpt-5.5 S3 随文解释清单（cases/S3_inline_glosses.md）。只读冻结数据。"""
import json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, stage2 as S, select_cases as SC
R = C.ROOT
ESENT = re.compile(r'(?<=[.!?…”"’])\s+(?=[“"‘A-Z])')
def esents(t): return [x.strip() for x in ESENT.split(t or '') if x.strip()]
def zsents(t): return [x for x in re.findall(r'[^。！？]*[。！？]?[”」]?', t) if x.strip()]
AIX = '重复｜拼写转换｜直译｜文外注释｜文内注释｜同义替换｜有限泛化｜绝对泛化｜归化｜删除｜自主创造'


def locate(text, rx, ratio):
    ss = esents(text)
    if not ss: return '（无）', '—'
    hit = [x for x in ss if rx and re.search(r'(?<![a-z])(' + rx + r')', x, re.I)]
    if hit: return hit[0], '按译法关键词定位'
    return ss[min(len(ss) - 1, int(ratio * len(ss)))], '按句子位置估计（待核对）'


def templates():
    rank = json.loads((R / 'cases' / 'csi_ranking.json').read_text(encoding='utf-8'))[:5]
    terms = dict(SC.TERMS)
    for x in rank:
        term = x['term']; rx = '|'.join(r for _, r in terms[term]); n = 0
        lines = [f'# 文化专有项编码表：{term}', '', f'- 出现于主库 35 篇原文的 {x["c"]} 个段落（以下列前 12 处）。按 Aixelá 的策略分类：{AIX}。',
                 '- “对应译句”只放包含该项的一句；“定位方式”说明译句是如何找出的。按位置估计的需要人工核对。人工译文受版权保护，本文件不进入 git。', '']
        for st in S.MAIN:
            src, _ = C.source_paras(S.cfg1, st); al = SC.aligned(st)
            for k, p in enumerate(src, 1):
                if term not in p or n >= 12: continue
                n += 1; zs = zsents(p); zi = next(i for i, s in enumerate(zs) if term in s); ratio = zi / max(1, len(zs))
                lines += [f'## {n}. {SC.name(st)} P{k}', f'原文：{zs[zi]}', '', '| 来源 | 对应译句 | 定位方式 | Aixelá 策略（待填） | 分析（待填） |', '|---|---|---|---|---|']
                rows = [('人工译文（文库）', al.get(k))]
                for m in SC.MODELS:
                    for s in ('S1', 'S2', 'S3'):
                        mp = SC.mpara('outputs_v1.0', m, s, 1, st); rows.append((f'{S.MID[m]} {s} run1', mp[k - 1] if mp and len(mp) >= k else None))
                for lab, t in rows:
                    sent, how = locate(t, rx, ratio) if t else ('（该段为合并对齐，略）', '—')
                    lines.append(f'| {lab} | {sent.replace("|", "／")} | {how} |  |  |')
                lines.append('')
        C.write_atomic(R / 'cases' / f'CSI_coding_{term}.md', '\n'.join(lines) + '\n'); print('template', term, n)


CUE = re.compile(r"\b(that is|i\.e\.|meaning|which means|known as|a term for|so-called|literally|a unit of|units? of (land|area|length|weight)|roughly|about (\d|one|two|three|seven|eight|nine)|o'clock|p\.m\.|a\.m\.|between (\w+ )?(seven|eight|nine|eleven|one|three|five) and|in the evening, between|an? (official|honorific|respectful) (title|term|form)|a title for|a (traditional|ritual|Buddhist|Taoist|Daoist) (\w+ )?(term|practice|custom|ceremony))\b", re.I)
GLOSS_ZH = ['时', '更', '鼓', '亩', '里', '两', '斤', '尺', '丈', '钱', '贯', '石', '斗'] + [t for t, _ in SC.TERMS]


def glosses():
    hits = []
    for st in [s['id'] for s in S.cfg1['stories']]:
        src, _ = C.source_paras(S.cfg1, st)
        for run in (1, 2, 3):
            s1 = SC.mpara('outputs_v1.0', 'openai', 'S1', run, st) or []; s3 = SC.mpara('outputs_v1.0', 'openai', 'S3', run, st) or []
            for k, p3 in enumerate(s3, 1):
                old = set(esents(s1[k - 1])) if len(s1) >= k else set()
                for sen in esents(p3):
                    if sen in old: continue
                    m = CUE.search(sen)
                    if not m: continue
                    s1hit = any(CUE.search(x) and m.group(0).lower() in x.lower() for x in old)
                    zh = [w for w in GLOSS_ZH if w in src[k - 1]] if len(src) >= k else []
                    hits.append({'story': SC.name(st), 'run': run, 'k': k, 'cue': m.group(0), 'snippet': sen[max(0, m.start() - 60): m.end() + 60].replace('\n', ' ')[:140],
                                 'in_S1': s1hit, 'zh': zh})
    new = [h for h in hits if not h['in_S1']]
    by_story = Counter(h['story'] for h in new)
    lines = ['# gpt-5.5 S3 的随文解释（第一阶段，outputs_v1.0）', '',
             '- 检测方法：S3 终稿中与同一运行编号的 S1 不同的句子里，出现解释性提示语（that is、meaning、known as、o\'clock、between … and …、a unit of 等）的位置；S1 中已有同一提示语的不计为 S3 新增。只用规则，可能漏检或误检，需人工核对。',
             f'- 共检出 {len(hits)} 处，其中 S3 新增 {len(new)} 处，涉及 {len(by_story)} 篇（3 次运行合计）。', '',
             '## 按篇目', '', '| 篇目 | S3 新增随文解释（处，3 次运行合计） |', '|---|---|'] + [f'| {s} | {n} |' for s, n in by_story.most_common()] + \
            ['', f'## 清单（全部 {len(hits)} 处；“S1 已有”表示同一运行的 S1 中已出现同一提示语，即该解释并非 S3 引入）', '', '| 篇目 | 运行 | 段落 | 提示语 | S1 已有 | 片段（≤140 字符） | 原文段中可能被解释的文化专有项或单位（规则匹配，待核对） |', '|---|---|---|---|---|---|---|'] + \
            [f'| {h["story"]} | run{h["run"]} | P{h["k"]} | {h["cue"]} | {"是" if h["in_S1"] else "否（S3 新增）"} | {h["snippet"].replace("|", "／")} | {"、".join(h["zh"]) or "—"} |' for h in hits]
    C.write_atomic(R / 'cases' / 'S3_inline_glosses.md', '\n'.join(lines) + '\n')
    print('glosses total', len(hits), 'new in S3', len(new), 'stories', len(by_story), by_story.most_common(6))


if __name__ == '__main__':
    (glosses() if sys.argv[1:] == ['glosses'] else (templates(), glosses()))
