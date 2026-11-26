"""①–③ 案例有效性核查（不改变已选案例）：专有名词/音译对低频词的影响、分词假象（缩写、连字符）对平均词长的影响、分句假象对从句数的影响。"""
import csv, json, math, re, statistics, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, features as F, stage2 as S, select_cases as SC
from wordfreq import zipf_frequency
R = C.ROOT
WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*(?:-[A-Za-z]+(?:['’][A-Za-z]+)*)*")


def analyse(text):
    doc = F.nlp()(text); sents = list(doc.sents)
    first = {s.start for s in sents}
    words = [t for t in doc if any(c.isalpha() for c in t.text) and not t.is_punct]
    nonprop = [w for w in words if w.pos_ != 'PROPN']
    low = [w for w in nonprop if zipf_frequency(w.text.lower(), 'en') < 3.0]
    def proper(w):                                   # 专有名词、人名音译、威妥玛拼音的判定（规则）
        return (w.text[:1].isupper() and w.i not in first) or bool(re.search(r"[a-z]['’][a-z]", w.text)) or w.text.lower() in ('ch', 'hsiao', 'chi')
    lowp = [w.text for w in low if proper(w)]
    low_c = [w for w in low if not proper(w)]; non_c = [w for w in nonprop if not proper(w)]
    mw = WORD.findall(text)                          # 缩写并回前词、连字符词算一个词
    wl_fix = statistics.mean(sum(c.isalpha() for c in w) for w in mw) if mw else float('nan')
    split_err = sum(1 for s in sents[1:] if s.text[:1].islower())          # 以小写开头的“句子”多为引号后误切
    clauses = sum(1 for t in doc if t.dep_ in F.CLAUSE_DEPS or (t.dep_ == 'conj' and t.pos_ == 'VERB'))
    return {'words': len(words), 'wl': statistics.mean(len(w.text) for w in words), 'wl_fix': wl_fix,
            'lf': len(low) / len(nonprop), 'lf_fix': len(low_c) / len(non_c) if non_c else float('nan'), 'low_proper': lowp,
            'low_other': [w.text for w in low_c], 'sents': len(sents), 'split_err': split_err,
            'cl': clauses / len(sents), 'cl_fix': clauses / max(1, len(sents) - split_err),
            'conn': [m.group(0) for m in F._CONN_RE.finditer(text)]}


def main():
    idx = [r for r in csv.DictReader(open(R / 'cases' / 'INDEX.csv', encoding='utf-8')) if r['类别'][0] in '①②③']
    st_of = {s.split('_', 1)[1]: s for s in S.MAIN}
    # 全部参与排序的人工段落组：原始与修正后的标准差（与选择时同一集合）
    hum = []
    for st in S.MAIN:
        for k, ht in SC.aligned(st).items():
            if SC.words(ht) >= SC.MINW: hum.append(analyse(ht))
    sd = {f: statistics.pstdev([h[f] for h in hum]) for f in ('wl', 'wl_fix', 'lf', 'lf_fix', 'cl', 'cl_fix')}
    med = {}
    out = ['# ①–③ 案例有效性核查', '', f'生成时间：{C.myt(C.utcnow()).strftime("%Y-%m-%d %H:%M")}（马来西亚时间）。不改变已选案例，只附核查结果。判定规则见 repro/CASE_STUDY_PLAN.md 第 5 节（该节在本核查之前提交）。',
           f'- 标准差取自全部参与排序的人工段落组（{len(hum)} 组），原始与修正口径分别计算。机译数值为 3 次运行平均，与选择时一致；低频词清单列 run1。',
           '- “专有名词或音译”判定：句中大写词、含内部撇号的词（如威妥玛拼音 Ch\'ing）；spaCy 已标为 PROPN 的词在原口径中本来就不计入低频词。',
           '- 分词修正：缩写（n\'t、\'s、\'m 等）并回前词，连字符词算一个词，词长只计字母。分句修正：以小写开头的“句子”视为引号后的误切。', '']
    rows = []
    for r in idx:
        st = st_of[r['篇名']]; k = int(r['段落'][1:]); m = 'openai' if r['模型'] == 'gpt-5.5' else 'deepseek'
        ht = SC.aligned(st)[k]; h = analyse(ht)
        ms = [analyse(SC.mpara('outputs_v1.0', m, 'S1', run, st)[k - 1]) for run in (1, 2, 3)]
        av = {f: statistics.mean(x[f] for x in ms) for f in ('words', 'wl', 'wl_fix', 'lf', 'lf_fix', 'cl', 'cl_fix')}
        rows.append((r, st, k, m, h, ms, av))
    for r, st, k, m, h, ms, av in rows:
        cat = r['类别'][0]
        if cat == '①':
            orig = (av['wl'] - h['wl']) / sd['wl'] + (av['lf'] - h['lf']) / sd['lf']
            fix = (av['wl_fix'] - h['wl_fix']) / sd['wl_fix'] + (av['lf_fix'] - h['lf_fix']) / sd['lf_fix']
        elif cat == '②': orig = (av['cl'] - h['cl']) / sd['cl']; fix = (av['cl_fix'] - h['cl_fix']) / sd['cl_fix']
        else: orig = fix = None
        if '中位数' in r['选择依据']: med[(cat, m)] = orig
        r['_orig'], r['_fix'] = orig, fix
    for r, st, k, m, h, ms, av in rows:
        cat = r['类别'][0]; orig, fix = r['_orig'], r['_fix']
        verdict = ''
        if orig is not None and '最大' in r['选择依据']:
            art = fix < orig / 2 or (med.get((cat, m)) is not None and fix < med[(cat, m)])
            verdict = '**偏离主要由假象造成**' if art else '偏离不是由假象造成（修正后仍明显）'
        elif orig is not None: verdict = '（中位数案例，不做假象判定）'
        out += [f'## {r["类别"]} · {r["模型"]} · {r["篇名"]} P{k}（{r["选择依据"][:40]}…）',
                f'- 段落词数：机译 {av["words"]:.0f}（3 次运行平均；run1 {ms[0]["words"]}），人工 {h["words"]}',
                f'- 平均词长：机译 {av["wl"]:.2f} → 修正分词 {av["wl_fix"]:.2f}；人工 {h["wl"]:.2f} → {h["wl_fix"]:.2f}；差值 {av["wl"] - h["wl"]:+.2f} → {av["wl_fix"] - h["wl_fix"]:+.2f}',
                f'- 低频词比例：机译 {100 * av["lf"]:.1f}% → 去掉专有名词或音译 {100 * av["lf_fix"]:.1f}%；人工 {100 * h["lf"]:.1f}% → {100 * h["lf_fix"]:.1f}%',
                f'- run1 低频词中的专有名词或音译：{", ".join(ms[0]["low_proper"]) or "无"}；其余低频词：{", ".join(ms[0]["low_other"][:25]) or "无"}',
                f'- 人工译文低频词中的专有名词或音译：{", ".join(h["low_proper"]) or "无"}',
                f'- 每句从句数：机译 {av["cl"]:.2f} → 修正分句 {av["cl_fix"]:.2f}；人工 {h["cl"]:.2f} → {h["cl_fix"]:.2f}；疑似误切：机译 run1 {ms[0]["split_err"]}/{ms[0]["sents"]} 句，人工 {h["split_err"]}/{h["sents"]} 句']
        if cat == '③':
            out.append(f'- 连接词（run1）：{", ".join(ms[0]["conn"])}；人工：{", ".join(h["conn"]) or "无"}；段落词数较少时每 100 词密度对少数词敏感')
        if orig is not None: out.append(f'- {"合成偏离" if cat == "①" else "z(每句从句数)"}：原始 {orig:+.2f} → 修正后 {fix:+.2f}　{verdict}')
        out.append('')
    C.write_atomic(R / 'cases' / 'VALIDITY_CHECK.md', '\n'.join(out) + '\n')
    for r, st, k, m, h, ms, av in rows:
        print(r['类别'], r['模型'], r['篇名'], f'P{k}', r['选择依据'][-12:], 'orig', None if r['_orig'] is None else round(r['_orig'], 2), 'fix', None if r['_fix'] is None else round(r['_fix'], 2), 'proper', ms[0]['low_proper'][:8])


if __name__ == '__main__':
    main()
