"""按 repro/CASE_STUDY_PLAN.md 的规则由程序选出案例（不做人为挑选）。只读冻结数据，不调用 API。
用法: python scripts/select_cases.py stage1     # ①–⑤：只用第一阶段数据（outputs_v1.0/、人工译文、qc/features_interim_*.csv）
      python scripts/select_cases.py stage2     # ⑥–⑧：outputs_v2.0/ 冻结后运行；结果追加到 cases/ 与 cases/INDEX.csv
"""
import csv, json, math, re, statistics, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C
import features as F
import stage2 as S
from pypinyin import lazy_pinyin

R = C.ROOT; CASES = R / 'cases'; CASES.mkdir(exist_ok=True)
MODELS = ['openai', 'deepseek']; MID = S.MID; RUNS = [1, 2, 3]
MINW = 40
def py(st): return ''.join(lazy_pinyin(st.split('_', 1)[1])).lower()
def name(st): return st.split('_', 1)[1]
def words(t): return len([w for w in t.split() if any(c.isalpha() for c in w)])
def conn(t): w = words(t); return 100 * len(F._CONN_RE.findall(t)) / w if w else float('nan')


def mpara(v, m, sysn, run, st):
    p = R / v / f'{MID[m]}_{sysn}_run{run}' / f'{name(st)}.txt'
    return F.paragraphs(p.read_text(encoding='utf-8')) if p.exists() else None


def aligned(st):
    """原文段落 k（从 1 计）→ 对齐的人工译文段落组文本；只收 1:k 对齐。"""
    hp = S.human_paras(st); out = {}
    for si, hi in S.align(st):
        if len(si) == 1: out[si[0] + 1] = ' '.join(hp[x] for x in hi)
    return out


INDEX = CASES / 'INDEX.csv'
FIELDS = ['类别', '模型', '篇名', '段落', '运行', '选择依据', '特征数值', '文件']
def add_index(row):
    new = not INDEX.exists()
    with open(INDEX, 'a', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, FIELDS)
        if new: w.writeheader()
        w.writerow(row)


def write_case(cat, model, st, k, run, basis, vals, src, human, machine, note):
    fn = f'{cat}_{model}_{name(st)}_P{k}.md'
    lines = [f'# 案例 {cat}', f'- 模型：{MID.get(model, model)}；篇名：{name(st)}（{st}）；段落：P{k}；展示运行：run{run}',
             f'- 选择依据：{basis}', '- 相关特征（机译 / 人工 / 差值）：' + '；'.join(f'{k2} {v}' for k2, v in vals.items()),
             f'- 说明（程序按数值生成，待研究者审阅）：{note}', '', '## 中文原文', src, '', '## 人工译文（文库，对齐段落组；受版权保护，不进入 git）', human or '（该段为 2:1 合并对齐或无对齐，略）', '']
    for lab, t in machine: lines += [f'## {lab}', t or '（无）', '']
    C.write_atomic(CASES / fn, '\n'.join(lines))
    add_index({'类别': cat, '模型': MID.get(model, model), '篇名': name(st), '段落': f'P{k}', '运行': f'run{run}', '选择依据': basis,
               '特征数值': json.dumps(vals, ensure_ascii=False), '文件': fn})
    return fn


# ---------- 第一阶段 ①–⑤ ----------
def para_table():
    rows = []
    for st in S.MAIN:
        src, _ = C.source_paras(S.cfg1, st); al = aligned(st)
        for k, ht in al.items():
            if words(ht) < MINW: continue
            ha = S.para_A(ht); hv = {'wl': ha['mean_word_length'], 'lf': ha['low_frequency_word_ratio'], 'cl': ha['clauses_per_sentence'], 'cd': conn(ht)}
            for m in MODELS:
                vs = []
                for r in RUNS:
                    mp = mpara('outputs_v1.0', m, 'S1', r, st)
                    if not mp or len(mp) < k or words(mp[k - 1]) < MINW: continue
                    a = S.para_A(mp[k - 1]); vs.append({'wl': a['mean_word_length'], 'lf': a['low_frequency_word_ratio'], 'cl': a['clauses_per_sentence'], 'cd': conn(mp[k - 1])})
                if len(vs) == 3:
                    rows.append({'st': st, 'k': k, 'm': m, 'h': hv, 'mv': {f: statistics.mean(v[f] for v in vs) for f in hv}})
    return rows


def pick(rows, key, kind):
    rows = sorted(rows, key=lambda r: (-key(r), py(r['st']), r['k']))
    if kind == 'max': return rows[0]
    asc = sorted(rows, key=lambda r: (key(r), py(r['st']), r['k'])); return asc[math.ceil(len(asc) / 2) - 1]


def stage1():
    if INDEX.exists(): INDEX.unlink()
    rows = para_table()
    sd = {f: statistics.pstdev([r['h'][f] for r in rows if r['m'] == 'openai']) for f in ('wl', 'lf', 'cl', 'cd')}   # 人工段落组只计一次
    z = lambda r, f: (r['mv'][f] - r['h'][f]) / sd[f]
    def show(r, cat, basis, vals, note):
        src, _ = C.source_paras(S.cfg1, r['st']); k = r['k']
        mach = [(f'{MID[r["m"]]} {s} run1', (mpara('outputs_v1.0', r['m'], s, 1, r['st']) or [''] * k)[k - 1]) for s in ('S1', 'S2', 'S3')]
        return write_case(cat, r['m'], r['st'], k, 1, basis, vals, src[k - 1], aligned(r['st']).get(k), mach, note)
    out = []
    for m in MODELS:
        rm = [r for r in rows if r['m'] == m]
        for kind, lab in (('max', '最大'), ('median', '中位数')):
            r = pick(rm, lambda r: z(r, 'wl') + z(r, 'lf'), kind)
            v = {'平均词长': f'{r["mv"]["wl"]:.2f} / {r["h"]["wl"]:.2f} / {r["mv"]["wl"] - r["h"]["wl"]:+.2f}',
                 '低频词比例%': f'{100 * r["mv"]["lf"]:.1f} / {100 * r["h"]["lf"]:.1f} / {100 * (r["mv"]["lf"] - r["h"]["lf"]):+.1f}',
                 '合成z': f'{z(r, "wl") + z(r, "lf"):+.2f}'}
            out.append(show(r, '①语域拔高', f'S1 段落合成偏离 z(平均词长)+z(低频词比例) {lab}（{len(rm)} 段参与，3 次运行平均）', v,
                            f'该段机译的平均词长比人工译文{"长" if r["mv"]["wl"] > r["h"]["wl"] else "短"} {abs(r["mv"]["wl"] - r["h"]["wl"]):.2f} 个字母，低频词比例{"高" if r["mv"]["lf"] > r["h"]["lf"] else "低"} {abs(100 * (r["mv"]["lf"] - r["h"]["lf"])):.1f} 个百分点，' + ('体现用词更正式、更偏的“语域拔高”。' if z(r, 'wl') + z(r, 'lf') > 0 else '本段并未体现语域拔高。')))
            r = pick(rm, lambda r: z(r, 'cl'), kind)
            v = {'每句从句数': f'{r["mv"]["cl"]:.2f} / {r["h"]["cl"]:.2f} / {r["mv"]["cl"] - r["h"]["cl"]:+.2f}', 'z': f'{z(r, "cl"):+.2f}'}
            out.append(show(r, '②句法复杂化', f'S1 段落 z(每句从句数) {lab}', v,
                            f'该段机译每句平均 {r["mv"]["cl"]:.2f} 个小句，人工译文 {r["h"]["cl"]:.2f} 个，' + ('机译把句子组织得更复杂（从属结构更多）。' if r['mv']['cl'] > r['h']['cl'] else '本段机译句法并不比人工译文复杂。')))
        r = pick(rm, lambda r: z(r, 'cd'), 'max')
        v = {'连接词/100词': f'{r["mv"]["cd"]:.2f} / {r["h"]["cd"]:.2f} / {r["mv"]["cd"] - r["h"]["cd"]:+.2f}', 'z': f'{z(r, "cd"):+.2f}'}
        out.append(show(r, '③衔接与显化', 'S1 段落 z(连接词密度) 最大', v, f'该段机译每 100 词用连接词 {r["mv"]["cd"]:.1f} 个，人工译文 {r["h"]["cd"]:.1f} 个，机译把逻辑关系显化得更多。'))
    out += csi(); out += self_rev()
    print('\n'.join(out))


TERMS = [('上人', [('僧侣', r'monk'), ('尊称', r'reverend|master'), ('圣人', r'holy man|saint'), ('隐士', r'recluse|hermit'), ('老者', r'old man|elder')]),
         ('学使', [('学政', r'education commissioner|commissioner of education|educational commissioner'), ('考官', r'examiner'), ('督学', r'superintendent|inspector'), ('音译', r'hsueh-shih|xueshi')]),
         ('佩刀', [('刀', r'knife'), ('剑', r'sword'), ('军刀', r'sabre|saber'), ('匕首', r'dagger'), ('音译或原文', r'佩刀')]),
         ('秀才', [('生员', r'licentiate'), ('学者', r'scholar'), ('学生', r'student'), ('音译', r"xiucai|hsiu-ts'ai"), ('书生', r'bachelor|graduate')]),
         ('孝廉', [('举人', r'provincial graduate|second degree|juren|chü-jen'), ('音译', r'xiaolian|hsiao-lien'), ('孝廉直译', r'filial and incorrupt|filial and honest')]),
         ('太史', [('史官', r'historian'), ('翰林', r'hanlin|academician'), ('音译', r'taishi'), ('官员', r'official')]),
         ('城隍', [('城隍神', r'city god|god of the city|town god'), ('守护神', r'guardian (deity|god)|tutelary'), ('音译', r"chenghuang|ch'eng-huang")]),
         ('阎罗', [('阎王', r'king of hell|king yama|yama'), ('冥王', r'lord of the underworld|lord of hell'), ('音译', r'yanluo|yen-lo')]),
         ('冥司', [('冥府', r'underworld|nether world|netherworld'), ('地狱', r'hell|infernal'), ('阴司官署', r'court of the dead|realm of the dead')]),
         ('判官', [('判官', r'judge'), ('书记', r'recorder|clerk'), ('官员', r'official|magistrate')]),
         ('姥姥', [('老妇', r'old woman|old lady'), ('祖母', r'grandmother|granny|grandma'), ('嬷嬷', r'nanny|matron'), ('音译', r'laolao')]),
         ('道士', [('道士', r'taoist (priest|monk)|daoist (priest|monk)'), ('道人', r'priest'), ('术士', r'magician|sorcerer')]),
         ('狐', [('狐狸', r'fox'), ('狐仙', r'fox(-| )?(spirit|fairy|immortal|demon)'), ('女狐', r'vixen')]),
         ('鬼', [('鬼', r'ghost'), ('幽灵', r'spirit|spectre|specter|phantom'), ('恶鬼', r'demon|devil|fiend')]),
         ('夜叉', [('夜叉', r'yaksha|yakṣa|yecha'), ('恶魔', r'demon|devil|fiend|ogre|monster')]),
         ('妾', [('妾', r'concubine'), ('小妾', r'mistress'), ('自称谦词', r'your humble servant|this humble')]),
         ('公子', [('少爷', r'young master'), ('公子', r'young (gentleman|lord|man)'), ('音译', r'gongzi|kung-tzu')]),
         ('先生', [('先生', r'sir|mister|mr\.'), ('老师', r'teacher|master'), ('绅士', r'gentleman')]),
         ('异史氏', [('记录者', r'chronicler'), ('史家', r'historian of the strange|recorder of the strange|the historian'), ('作者', r'the author')])]


def cat_of(text, cats):
    if text is None: return None
    for lab, rx in cats:
        if re.search(r'(?<![a-z])(' + rx + r')', text, re.I): return lab
    return '其他/未译出'


def csi():
    res = []
    for term, cats in TERMS:
        occ = []
        for st in S.MAIN:
            src, _ = C.source_paras(S.cfg1, st); al = aligned(st)
            for k, p in enumerate(src, 1):
                if term in p: occ.append((st, k, al.get(k)))
        if len(occ) < 2: continue
        cm = {m: Counter() for m in MODELS}; ch = Counter()
        for st, k, ht in occ:
            for m in MODELS:
                for r in RUNS:
                    mp = mpara('outputs_v1.0', m, 'S1', r, st); cm[m][cat_of(mp[k - 1] if mp and len(mp) >= k else None, cats)] += 1
            if ht: ch[cat_of(ht, cats)] += 1
        main = {m: min(cm[m].items(), key=lambda x: (-x[1], x[0]))[0] for m in MODELS}
        hmain = min(ch.items(), key=lambda x: (-x[1], x[0]))[0] if ch else None
        a = int(main['openai'] != main['deepseek']); b = sum(main[m] != hmain for m in MODELS)
        res.append({'term': term, 'a': a, 'b': b, 'c': len(occ), 'main': main, 'h': hmain, 'cm': cm, 'ch': ch, 'occ': occ, 'cats': cats})
    res.sort(key=lambda x: (-x['a'], -x['b'], -x['c'], ''.join(lazy_pinyin(x['term']))))
    sel = res[:5]; out = []
    for x in sel:
        st, k, ht = x['occ'][0]; src, _ = C.source_paras(S.cfg1, st)
        mach = [(f'{MID[m]} S1 run1', (mpara('outputs_v1.0', m, 'S1', 1, st) or [''] * k)[k - 1]) for m in MODELS]
        vals = {'出现次数': x['c'], '两模型主要译法': f'gpt-5.5={x["main"]["openai"]}；DeepSeek={x["main"]["deepseek"]}', '人工主要译法': x['h'],
                'gpt-5.5分布': dict(x['cm']['openai']), 'DeepSeek分布': dict(x['cm']['deepseek']), '人工分布': dict(x['ch'])}
        note = (f'“{x["term"]}”两个模型的主要译法{"不一致" if x["a"] else "一致"}，与人工译文主要译法不同的模型有 {x["b"]} 个；'
                f'可按 Aixelá 的分类和归化/异化讨论这一处理（以程序判定的译法类别为准，待研究者核对）。')
        out.append(write_case('④文化专有项', 'both', st, k, 1, f'词表条目“{x["term"]}”：a={x["a"]}，b={x["b"]}，c={x["c"]}（排序第 {sel.index(x) + 1}）', vals, src[k - 1], ht, mach, note))
    C.write_atomic(CASES / 'csi_ranking.json', json.dumps([{k: (v if k not in ('cm', 'ch', 'occ', 'cats') else None) for k, v in x.items()} for x in res], ensure_ascii=False, indent=1))
    return out


def self_rev():
    out = []
    for m, tag in (('openai', 'gpt55'), ('deepseek', 'deepseek')):
        rows = list(csv.DictReader(open(R / 'qc' / f'features_interim_{tag}.csv', encoding='utf-8')))
        hum = {r['story']: r for r in rows if r['system'] == 'HUMAN'}
        def avg(sysn, st, f):
            v = [float(r[f]) for r in rows if r['system'] == sysn and r['story'] == st and r[f] not in ('', 'nan') and not math.isnan(float(r[f]))]
            return statistics.mean(v) if v else float('nan')
        def dist(sysn, st):
            z = []
            for f in F.B:
                hv = [float(hum[x][f]) for x in S.MAIN if not math.isnan(float(hum[x][f]))]; sdv = statistics.pstdev(hv)
                a, h = avg(sysn, st, f), float(hum[st][f])
                if sdv and not math.isnan(a) and not math.isnan(h): z.append(((a - h) / sdv) ** 2)
            return math.sqrt(statistics.mean(z)) if z else float('nan')
        ch = [(dist('S3', st) - dist('S1', st), st) for st in S.MAIN]
        mx = sorted(ch, key=lambda x: (-x[0], py(x[1])))[0]; zr = sorted(ch, key=lambda x: (abs(x[0]), py(x[1])))[0]
        for (dv, st), lab in ((mx, '变化量最大（最不降反升）'), (zr, '变化量最接近 0')):
            src, _ = C.source_paras(S.cfg1, st); al = aligned(st)
            cand = []
            for k, ht in al.items():
                mp = mpara('outputs_v1.0', m, 'S1', 1, st)
                if mp and len(mp) >= k and words(ht) >= MINW and words(mp[k - 1]) >= MINW: cand.append((abs(conn(mp[k - 1]) - conn(ht)), k))
            k = sorted(cand, key=lambda x: (-x[0], x[1]))[0][1] if cand else 1
            mach = [(f'{MID[m]} {s} run1', (mpara('outputs_v1.0', m, s, 1, st) or [''] * k)[k - 1]) for s in ('S1', 'S2', 'S3')]
            vals = {'B组距离S1': f'{dist("S1", st):.3f}', 'B组距离S3': f'{dist("S3", st):.3f}', '变化量': f'{dv:+.3f}'}
            note = (f'多智能体评审—修改（S3）后，本篇 B 组风格距离{"反而增大" if dv > 0 else "几乎不变"}（{dv:+.3f}），'
                    '说明通用的评审—修改流程没有把译文推向人工译文的篇章风格。展示段为连接词密度差最大的段落。')
            out.append(write_case('⑤自我修改无效', m, st, k, 1, f'篇目级 B 组风格距离 S3−S1 {lab}（3 次运行平均）', vals, src[k - 1], al.get(k), mach, note))
    return out


# ---------- 第二阶段 ⑥–⑧（outputs_v2.0 冻结后运行） ----------
def stage2():
    if not (R / 'outputs_v2.0' / 'MANIFEST.csv').exists(): sys.exit('outputs_v2.0 尚未冻结，不运行')
    ch = {}
    for l in (R / 'logs' / 'stage2' / 'chains.jsonl').read_text(encoding='utf-8').splitlines():
        r = json.loads(l); ch[(r['model'], r['system'], r['run'], r['story'])] = r
    def diag(m, run, st):
        p = R / 'logs' / 'stage2' / 'diagnosis' / f'{C.call_id(m, "SPAR", run, st, "diagnosis")}.json'
        return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None
    def first_changed(m, run, st):
        a = mpara('outputs_v1.0', m, 'S1', run, st); b = mpara('outputs_v2.0', m, 'SPAR', run, st)
        for i, (x, y) in enumerate(zip(a or [], b or []), 1):
            if x.strip() != y.strip(): return i, x, y
        return 1, (a or [''])[0], (b or [''])[0]
    out = []
    for m in MODELS:
        sp = [r for k, r in ch.items() if k[0] == m and k[1] == 'SPAR']
        mod = [r for r in sp if r.get('triggered') and r.get('final_round', 0) >= 1]
        if mod:
            key = lambda r: r['D0'] - r['final_D']
            for kind, lab in (('max', '最大'), ('median', '中位数')):
                srt = sorted(mod, key=lambda r: (-key(r), py(r['story']), r['run'])) if kind == 'max' else sorted(mod, key=lambda r: (key(r), py(r['story']), r['run']))
                r = srt[0] if kind == 'max' else srt[math.ceil(len(srt) / 2) - 1]
                k, a, b = first_changed(m, r['run'], r['story']); src, _ = C.source_paras(S.cfg1, r['story'])
                out.append(write_case('⑥SPAR成功', m, r['story'], k, r['run'], f'实际被修改的 SPAR 链条中 D 下降幅度{lab}（{len(mod)} 条参与）',
                                      {'D0': f'{r["D0"]:.3f}', '终选D': f'{r["final_D"]:.3f}', '下降': f'{key(r):.3f}', 'τ': f'{r["tau"]:.3f}', '终选轮次': r['final_round']},
                                      src[k - 1], aligned(r['story']).get(k), [(f'{MID[m]} S1 初稿 run{r["run"]}', a), (f'{MID[m]} SPAR 终稿 run{r["run"]}', b)],
                                      f'SPAR 按计算诊断改写后，加权偏离度 D 由 {r["D0"]:.2f} 降到 {r["final_D"]:.2f}；展示第一处被修改的段落。'))
        else: out.append(f'⑥ {m}：没有实际被修改的 SPAR 链条，无法选出（记入 INDEX）')
        # ⑦a 忠实度回退
        fails = []
        for r in sp:
            d = diag(m, r['run'], r['story'])
            for rd in (d or {}).get('rounds', []):
                for pk, v in rd.get('fidelity', {}).items():
                    if v[0] == 'FAIL': fails.append((py(r['story']), r['run'], rd['round'], int(pk[1:]), r, v[1]))
        if fails:
            _, run, rnd, k, r, reason = sorted(fails, key=lambda x: x[:4])[0]; st = r['story']; src, _ = C.source_paras(S.cfg1, st)
            raw = json.loads((R / 'raw' / 'stage2' / f'{C.call_id(m, "SPAR", run, st, f"SPAR_revise{rnd}")}.json').read_text(encoding='utf-8'))
            rej = S.parse_labeled(raw['parsed']['text']).get(k, '')
            out.append(write_case('⑦a忠实度回退', m, st, k, run, f'忠实度检查判 FAIL 的段落（按篇名拼音→运行→轮次→段落排序第 1 例，共 {len(fails)} 例）', {'轮次': rnd, '检查理由': reason},
                                  src[k - 1], aligned(st).get(k), [(f'{MID[m]} 修改前（初稿或上一轮）', (mpara('outputs_v1.0', m, 'S1', run, st) or [''] * k)[k - 1]), (f'{MID[m]} 被拒绝的改写（第 {rnd} 轮）', rej)],
                                  f'改写引入了意义偏差（检查理由：{reason}），该段被回退，说明忠实度检查拦下了风格改写带来的错译。'))
        else: out.append(f'⑦a {m}：没有忠实度回退的段落')
        rev = [r for r in sp if r.get('triggered') and r.get('final_round', 1) == 0 and any(x.get('accepted') for x in r.get('rounds', []))]
        if rev:
            r = sorted(rev, key=lambda r: (py(r['story']), r['run']))[0]; d = diag(m, r['run'], r['story']); st = r['story']; src, _ = C.source_paras(S.cfg1, st)
            rd = [x for x in d['rounds'] if x.get('accepted')][0]; k = rd['accepted'][0]
            out.append(write_case('⑦b整体回退', m, st, k, r['run'], f'两轮都没有使 D 下降而回退为初稿（按篇名拼音→运行排序第 1 例，共 {len(rev)} 例）',
                                  {'D0': f'{r["D0"]:.3f}', '各轮D': [round(x.get('D_after', float('nan')), 3) for x in d['rounds']]}, src[k - 1], aligned(st).get(k),
                                  [(f'{MID[m]} 初稿（最终保留）', (mpara('outputs_v1.0', m, 'S1', r['run'], st) or [''] * k)[k - 1])],
                                  '改写后的计算偏离度没有下降，本地保护把整篇回退为初稿，避免了无效或过度的修改。'))
        else: out.append(f'⑦b {m}：没有整体回退的链条')
        # ⑧ 模型自评失灵
        cand = []
        for (mm, s, run, st), r in ch.items():
            if mm == m and s == 'S5' and not r.get('triggered'):
                spr = ch.get((m, 'SPAR', run, st))
                if spr: cand.append((spr['D0'] - spr['tau'], py(st), run, st, r, spr))
        if cand:
            gap, _, run, st, r5, spr = sorted(cand, key=lambda x: (-x[0], x[1], x[2]))[0]; src, _ = C.source_paras(S.cfg1, st)
            d = diag(m, run, st); k = (d['initial'].get('targets') or [1])[0]
            out.append(write_case('⑧模型自评失灵', m, st, k, run, f'S5 未触发且 SPAR 的 D0−τ 最大（{len(cand)} 条参与）',
                                  {'S5首次评分': r5.get('score0'), 'θ': r5.get('theta'), 'D0': f'{spr["D0"]:.3f}', 'τ': f'{spr["tau"]:.3f}', 'D0−τ': f'{gap:.3f}'},
                                  src[k - 1], aligned(st).get(k), [(f'{MID[m]} S1 初稿 run{run}', (mpara('outputs_v1.0', m, 'S1', run, st) or [''] * k)[k - 1])],
                                  f'模型自评分数 {r5.get("score0")} 未超过阈值 {r5.get("theta")}，认为无需修改；但计算测量的偏离度 D0={spr["D0"]:.2f} 远高于 τ={spr["tau"]:.2f}。展示 SPAR 定位的第一个目标段落。'))
        else: out.append(f'⑧ {m}：没有符合条件的篇目')
    for x in out:
        if not x.endswith('.md'): add_index({'类别': x.split(' ')[0], '模型': x.split(' ')[1].rstrip('：'), '篇名': '', '段落': '', '运行': '', '选择依据': x, '特征数值': '', '文件': ''})
    print('\n'.join(out))


if __name__ == '__main__':
    {'stage1': stage1, 'stage2': stage2}[sys.argv[1]]()
