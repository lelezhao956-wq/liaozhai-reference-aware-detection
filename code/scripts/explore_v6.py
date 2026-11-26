#!/usr/bin/env python3
"""v6 reviewer-driven checks (exploratory; plan repro/EXPLORATORY_PLAN_v6.md committed before running).

Stages:  analysis | f1 | z3 | final      (add --smoke for a tiny end-to-end test)
- analysis : LOTO training composition, text-length statistics, hybrid ablation (i/ii/iii) and
             standardised feature coefficients, training-calibrated zero-shot direction (Z1a/Z1b/Z2),
             operating points for existing F1/(iii) LOTO scores, story-level prevalence-neutral AUROC.
- f1       : RoBERTa LOTO refits: raw text x 3 seeds, normalised text x 1 seed; each fit also scores
             300-word truncations of the test texts and the training human texts (for a threshold).
- z3       : Binoculars (observer Qwen2.5-1.5B, performer Qwen2.5-1.5B-Instruct).
- final    : metrics, paired differences with (iii), operating points, SUMMARY.md.
Nothing in results_v5/ is modified.
"""
from __future__ import annotations
import argparse, csv, json, math, re, sys, time, unicodedata
from collections import defaultdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import explore_v5 as V5
V4 = V5.V4
V2 = V5.V2
A1 = V4.A1

OUT = ROOT / 'results_v6'
SEEDS = [20261124, 20261125, 20261126]
OBS_MODEL, OBS_REV = 'Qwen/Qwen2.5-1.5B', '8faed761d45a263340a0528343f099c05c9a4323'
PERF_MODEL, PERF_REV = 'Qwen/Qwen2.5-1.5B-Instruct', '989aa7980e4cf806f80c7fef2b1adb7bc71aa306'
TRUNC = 300
SMOKE = False


def log(msg):
    print(time.strftime('%H:%M:%S'), msg, flush=True)


def out_dir():
    d = OUT / ('smoke' if SMOKE else '')
    (d / 'cache').mkdir(parents=True, exist_ok=True)
    return d


def wcsv(name, rows):
    with open(out_dir() / name, 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows(rows)


def all_rows():
    rows = V5.input_rows(False)
    if SMOKE:
        keep = {t: sorted(ss)[:2] for t, ss in V4.TR.items()}
        V4.TR.clear(); V4.TR.update(keep)
        st = {s for ss in keep.values() for s in ss}
        rows = [r for r in rows if r['story'] in st and (r['group'] == 'HUMAN' or (r['system'] in ('S1', 'S2') and str(r['run']) == '1'))]
    return rows


def loto_sets(rows, target):
    stories = set(V4.TR[target])
    train_st = {s for t, ss in V4.TR.items() if t != target for s in ss} - stories
    train = [r for r in rows if r['story'] in train_st and ((r['group'] == 'HUMAN' and r.get('translator') != target)
             or (r['group'] != 'HUMAN' and r['system'] in V4.BASE))]
    test = [r for r in rows if r['story'] in stories and ((r['group'] == 'HUMAN' and r.get('translator') == target) or r['group'] != 'HUMAN')]
    return train, test


def split(score, rows):
    hs, ms = defaultdict(list), defaultdict(list)
    for r in rows:
        v = score.get(r['sha'])
        if v is None or (isinstance(v, float) and math.isnan(v)):
            continue
        (hs if r['group'] == 'HUMAN' else ms)[r['story']].append(float(v))
    return hs, ms, sorted(set(hs) | set(ms))


def metr(score, rows):
    hs, ms, st = split(score, rows)
    return V4.metrics_ci(hs, ms, st)


def paired(sa, sb, rows):
    common = [r for r in rows if r['sha'] in sa and r['sha'] in sb]
    ha, ma, st = split(sa, common); hb, mb, _ = split(sb, common)
    pt = A1.auroc(*V4._vals(ha, ma, st)) - A1.auroc(*V4._vals(hb, mb, st))
    ds = []
    for idx in V4.boot(st):
        ss = [st[j] for j in idx]
        pa, na = V4._vals(ha, ma, ss); pb, nb = V4._vals(hb, mb, ss)
        if len(pa) and len(na):
            ds.append(A1.auroc(pa, na) - A1.auroc(pb, nb))
    ds = np.array(ds); B = len(ds)
    p = 2 * min((ds <= 0).mean(), (ds >= 0).mean())
    return {'delta': pt, 'lo': np.percentile(ds, 2.5), 'hi': np.percentile(ds, 97.5),
            'p_two_sided': max(p, 1 / (B + 1)), 'n_boot': B, 'n_stories': len(st)}


def oprate(pmachine, rows, thr):
    """Share of human texts flagged (p_machine > thr) and of machine texts flagged, story bootstrap CI."""
    hs, ms, st = split(pmachine, rows)
    def rates(ss):
        h = [x for s in ss for x in hs.get(s, [])]; m = [x for s in ss for x in ms.get(s, [])]
        return (np.mean(np.array(h) > thr) if h else np.nan), (np.mean(np.array(m) > thr) if m else np.nan)
    fpr, tpr = rates(st); bf, bt = [], []
    for idx in V4.boot(st):
        a, b = rates([st[j] for j in idx]); bf.append(a); bt.append(b)
    return {'threshold': thr, 'human_flagged': fpr, 'human_flagged_lo': np.nanpercentile(bf, 2.5), 'human_flagged_hi': np.nanpercentile(bf, 97.5),
            'machine_flagged': tpr, 'machine_flagged_lo': np.nanpercentile(bt, 2.5), 'machine_flagged_hi': np.nanpercentile(bt, 97.5),
            'n_human': sum(len(v) for v in hs.values()), 'n_machine': sum(len(v) for v in ms.values()), 'n_stories': len(st)}


def story_level(score, rows):
    """Prevalence-neutral check: one human score vs the mean machine score per story."""
    hs, ms, st = split(score, rows)
    st = [s for s in st if hs.get(s) and ms.get(s)]
    H = {s: float(np.mean(hs[s])) for s in st}; M = {s: float(np.mean(ms[s])) for s in st}
    au = A1.auroc(np.array([H[s] for s in st]), np.array([M[s] for s in st])); b = []
    for idx in V4.boot(st):
        ss = [st[j] for j in idx]; b.append(A1.auroc(np.array([H[s] for s in ss]), np.array([M[s] for s in ss])))
    return {'AUROC_story_level': au, 'lo': np.percentile(b, 2.5), 'hi': np.percentile(b, 97.5), 'n_stories': len(st)}


def text_of(r):
    return Path(r['path']).read_text(encoding='utf-8')


def normalise(t):
    t = unicodedata.normalize('NFKD', t)
    t = ''.join(c for c in t if not unicodedata.combining(c))
    t = t.translate(str.maketrans({'“': '"', '”': '"', '‘': "'", '’': "'", '—': ' - ', '–': '-', '…': '...'}))
    return re.sub(r'\s+', ' ', t).strip()


def normalise_punct(t):
    """v6b (plan repro/EXPLORATORY_PLAN_v6b.md): normalise() plus removal of the spacing around
    punctuation and quotation marks that is specific to the Giles 1916 edition."""
    t = normalise(t)
    t = re.sub(r'\s+([;:?!,.])', r'\1', t)                 # space before punctuation
    t = re.sub(r'(^|\s)"\s+', r'\1"', t)                    # space after an opening quotation mark
    t = re.sub(r'(?<=[\w,.?!;:])\s+"(?=\s|$)', '"', t)       # space before a closing quotation mark
    return t


def truncate(t, n=TRUNC):
    return ' '.join(t.split()[:n])


def lex_stats(t):
    w = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", t)
    first = [x.lower() for x in w[:TRUNC]]
    return len(t.split()), (np.mean([len(x) for x in w]) if w else np.nan), (len(set(first)) / len(first) if first else np.nan)


# ---------------------------------------------------------------- analysis (cheap)
def stage_analysis():
    t0 = time.time(); d = out_dir(); rows = all_rows()
    # 1. LOTO training composition
    fitmeta = {}
    p = V5.OUT / 'cache' / 'f1_completed_fits.json'
    if p.exists():
        fitmeta = {k: v['metadata'] for k, v in json.loads(p.read_text()).items() if k.startswith('loto-')}
    comp = [['held_out', 'train_story_titles', 'train_human_texts', 'train_human_by_translator', 'train_machine_texts',
             'test_human_texts', 'test_machine_texts', 'test_stories', 'F1_v5_human_blocks', 'F1_v5_machine_blocks_after_3to1_cap',
             'note']]
    for t in V4.TR:
        tr, te = loto_sets(rows, t)
        byt = defaultdict(int)
        for r in tr:
            if r['group'] == 'HUMAN': byt[r['translator']] += 1
        m = fitmeta.get(f'loto-{t}', {})
        comp.append([t, len({r['story'] for r in tr}), sum(byt.values()), ';'.join(f'{k}:{v}' for k, v in sorted(byt.items())),
                     sum(r['group'] != 'HUMAN' for r in tr), sum(r['group'] == 'HUMAN' for r in te), sum(r['group'] != 'HUMAN' for r in te),
                     len({r['story'] for r in te}), m.get('human_blocks', ''), m.get('machine_blocks', ''),
                     'F1 and (iii) LOTO use the same train/test texts; F1 undersamples machine chunks, (iii) uses class weights'])
    wcsv('loto_training_composition.csv', comp); log('composition done')
    # 2. length / lexical statistics by translator (human vs machine texts of that translator's stories)
    ls = [['translator', 'class', 'n_texts', 'words_median', 'words_min', 'words_max', 'mean_word_length', 'type_token_ratio_first300']]
    for t, ss in V4.TR.items():
        for cls in ('HUMAN', 'MT'):
            sel = [r for r in rows if r['story'] in ss and ((cls == 'HUMAN' and r['group'] == 'HUMAN' and r['translator'] == t) or (cls == 'MT' and r['group'] != 'HUMAN'))]
            st = [lex_stats(text_of(r)) for r in sel]
            if not st: continue
            a = np.array(st, dtype=float)
            ls.append([t, cls, len(sel), np.median(a[:, 0]), a[:, 0].min(), a[:, 0].max(), np.nanmean(a[:, 1]), np.nanmean(a[:, 2])])
    wcsv('length_lexical_by_translator.csv', ls); log('length stats done')
    # 3. Hybrid ablation (i embeddings only, ii features only, iii both) under LOTO + standardised coefficients
    abl = [['held_out', 'detector', 'AUROC', 'AUROC_lo', 'AUROC_hi', 'AUPRC', 'n_human', 'n_MT', 'n_stories']]
    coef = [['held_out', 'detector', 'feature', 'standardised_coefficient (positive = human)']]
    for t in V4.TR:
        tr_st = sorted({s for tt, ss in V4.TR.items() if tt != t for s in ss} - set(V4.TR[t]))
        tr = [V4.human(tt, s) for tt, ss in V4.TR.items() if tt != t for s in ss if s in tr_st] + V4.machine(tr_st, V4.BASE_SYS)
        te = [V4.human(t, s) for s in V4.TR[t]] + V4.machine(V4.TR[t], V4.ALL_SYS)
        if SMOKE:
            tr = [it for it in tr if it['group'] == 'HUMAN' or (it['system'] in ('S1', 'S2') and str(it['run']) == '1')]
            te = [it for it in te if it['group'] == 'HUMAN' or (it['system'] in ('S1', 'S2') and str(it['run']) == '1')]
        fx, ex = V5._build_feature_embedding(tr + te)
        for det in ('i', 'ii', 'iii'):
            clf, _, _, pp = V2.fit_predict(tr, te, fx, ex, det)
            sc = {it['sha']: float(p) for it, p in zip(te, pp)}
            mm = metr(sc, [dict(it) for it in te])
            abl.append([t, det, mm['AUROC'], mm['AUROC_lo'], mm['AUROC_hi'], mm['AUPRC'], mm['n_human'], mm['n_MT'], mm['n_stories']])
            if det in ('ii', 'iii'):
                w = clf.coef_[0][-len(V2.FEATS):]
                coef += [[t, det, f, float(c)] for f, c in zip(V2.FEATS, w)]
    wcsv('hybrid_ablation_loto.csv', abl); wcsv('hybrid_coefficients_loto.csv', coef); log('ablation done')
    # 4. existing v5 scores: calibrated zero-shot direction, operating points, story-level AUROC
    _, method = V5._load_method_scores(V5.OUT)
    zc = [['held_out', 'method', 'train_AUROC_prespecified_direction', 'direction_used', 'test_AUROC', 'test_AUROC_lo', 'test_AUROC_hi', 'test_AUPRC', 'n_human', 'n_MT', 'n_stories']]
    sl = [['held_out', 'method', 'AUROC_story_level', 'lo', 'hi', 'n_stories']]
    op = [['held_out', 'method', 'rule', 'threshold', 'human_flagged', 'lo', 'hi', 'machine_flagged', 'lo', 'hi', 'n_human', 'n_machine', 'n_stories']]
    for t in V4.TR:
        tr, te = loto_sets(rows, t)
        for mth in ('Z1a', 'Z1b', 'Z2'):
            sc = method[mth]; ha, ma, _ = split(sc, tr)
            tr_au = A1.auroc(*V4._vals(ha, ma, sorted(set(ha) | set(ma))))
            sign = 1.0 if tr_au >= 0.5 else -1.0
            mm = metr({k: sign * v for k, v in sc.items()}, te)
            zc.append([t, mth, tr_au, 'prespecified' if sign > 0 else 'reversed', mm['AUROC'], mm['AUROC_lo'], mm['AUROC_hi'], mm['AUPRC'], mm['n_human'], mm['n_MT'], mm['n_stories']])
        for mth in ('F1', 'iii'):
            sc = method[mth].get(f'loto_{t}', {})
            s = story_level(sc, te); sl.append([t, mth, s['AUROC_story_level'], s['lo'], s['hi'], s['n_stories']])
            pm = {k: 1 - v for k, v in sc.items()}  # both stored as P(human)
            o = oprate(pm, te, 0.5)
            op.append([t, mth, 'default p_machine>0.5', 0.5, o['human_flagged'], o['human_flagged_lo'], o['human_flagged_hi'],
                       o['machine_flagged'], o['machine_flagged_lo'], o['machine_flagged_hi'], o['n_human'], o['n_machine'], o['n_stories']])
    wcsv('zero_shot_calibrated_direction_loto.csv', zc); wcsv('story_level_auroc_loto.csv', sl); wcsv('operating_points_v5_scores.csv', op)
    log(f'analysis stage done in {time.time() - t0:.0f}s')


# ---------------------------------------------------------------- F1 refits
def stage_f1(device=None, only=None):
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup
    device = device or V5.select_device(); d = out_dir(); rows = all_rows()
    tok = AutoTokenizer.from_pretrained(V5.F1_MODEL, revision=V5.F1_REVISION, local_files_only=True)
    cache_p = d / 'cache' / 'f1v6_fits.json'
    done = json.loads(cache_p.read_text()) if cache_p.exists() else {}
    variants = [('raw', s) for s in SEEDS] + [('norm', SEEDS[0])]
    if SMOKE: variants = [('raw', SEEDS[0]), ('norm', SEEDS[0])]
    if only: variants = only
    for kind, seed in variants:
        tf = {'norm': normalise, 'normp': normalise_punct}.get(kind, lambda x: x)
        for t in V4.TR:
            tag = f'{kind}-s{seed}-{t}'
            if tag in done: continue
            t0 = time.time(); tr, te = loto_sets(rows, t)
            rng = np.random.default_rng(seed)
            hb = [(ids, 1) for r in tr if r['group'] == 'HUMAN' for ids in V5.token_blocks(tf(text_of(r)), tok)]
            mb = [(ids, 0) for r in tr if r['group'] != 'HUMAN' for ids in V5.token_blocks(tf(text_of(r)), tok)]
            cap = 3 * len(hb)
            if len(mb) > cap: mb = [mb[i] for i in sorted(rng.choice(len(mb), cap, replace=False))]
            ex = hb + mb; torch.manual_seed(seed)
            model = AutoModelForSequenceClassification.from_pretrained(V5.F1_MODEL, revision=V5.F1_REVISION, num_labels=2,
                                                                       ignore_mismatched_sizes=True, local_files_only=True).to(device)
            opt = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=.01)
            epochs = 1 if SMOKE else 3; total = 1 if SMOKE else max(1, math.ceil(len(ex) / 8) * epochs)
            sch = get_linear_schedule_with_warmup(opt, math.ceil(total * .1), total); pad = tok.pad_token_id or 0
            model.train()
            for ep in range(epochs):
                order = rng.permutation(len(ex))
                for j in range(0, len(order), 8):
                    b = [ex[k] for k in order[j:j + 8]]; mx = max(len(z[0]) for z in b)
                    ids = torch.tensor([z[0] + [pad] * (mx - len(z[0])) for z in b], device=device); mask = (ids != pad).long()
                    lab = torch.tensor([z[1] for z in b], device=device); opt.zero_grad()
                    model(input_ids=ids, attention_mask=mask, labels=lab).loss.backward(); opt.step(); sch.step()
                    if SMOKE: break
                if SMOKE: break
            model.eval()
            def pm(text):
                vals, wts = [], []
                for ids in V5.token_blocks(text, tok):
                    with torch.no_grad():
                        vals.append(torch.softmax(model(torch.tensor([ids], device=device)).logits.float(), -1)[0, 0].item())
                    wts.append(max(1, len(tok.decode(ids, skip_special_tokens=True).split())))
                return float(np.average(vals, weights=wts)) if vals else float('nan')
            full = {r['sha']: pm(tf(text_of(r))) for r in te}
            trunc = {r['sha']: pm(truncate(tf(text_of(r)))) for r in te}
            train_h = [pm(tf(text_of(r))) for r in tr if r['group'] == 'HUMAN']
            done[tag] = {'seed': seed, 'kind': kind, 'held_out': t, 'device': device, 'human_blocks': len(hb), 'machine_blocks': len(mb),
                         'pmachine_full': full, 'pmachine_trunc300': trunc, 'train_human_pmachine': train_h, 'seconds': round(time.time() - t0)}
            cache_p.write_text(json.dumps(done))
            del model, opt, sch
            import gc; gc.collect()
            if device == 'mps': torch.mps.empty_cache()
            log(f'F1 {tag} done in {time.time() - t0:.0f}s')
    log('f1 stage done')


# ---------------------------------------------------------------- Binoculars
def stage_z3(device=None):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    device = device or V5.select_device(); d = out_dir(); rows = all_rows()
    dtype = torch.float16 if device == 'mps' else torch.float32
    tok = AutoTokenizer.from_pretrained(OBS_MODEL, revision=OBS_REV, local_files_only=True)
    obs = AutoModelForCausalLM.from_pretrained(OBS_MODEL, revision=OBS_REV, dtype=dtype, local_files_only=True).to(device).eval()
    perf = AutoModelForCausalLM.from_pretrained(PERF_MODEL, revision=PERF_REV, dtype=dtype, local_files_only=True).to(device).eval()
    cache_p = d / 'cache' / 'z3_binoculars_by_sha.json'
    cache = json.loads(cache_p.read_text()) if cache_p.exists() else {}
    todo = {}
    for r in rows: todo.setdefault(r['sha'], r)
    todo = [r for s, r in todo.items() if s not in cache]
    t0 = time.time(); n = 0
    for r in todo:
        vals, wts = [], []
        for ids in V5.sentence_token_chunks(text_of(r), tok, V5.MAX_TOKENS):
            if len(ids) < 2: continue
            x = torch.tensor([ids], device=device)
            with torch.no_grad():
                lo = obs(x).logits[0, :-1].float(); lp = perf(x).logits[0, :-1].float()
                tgt = x[0, 1:]
                log_ppl = torch.nn.functional.cross_entropy(lp, tgt).item()          # performer log-perplexity
                x_ppl = (-(torch.softmax(lo, -1) * torch.log_softmax(lp, -1)).sum(-1)).mean().item()  # observer-performer cross-perplexity
            vals.append(log_ppl / x_ppl); wts.append(V5.chunk_weight(ids, tok))
        cache[r['sha']] = {'binoculars': float(np.average(vals, weights=wts)) if vals else None, 'n_chunks': len(vals)}
        n += 1
        if n % 25 == 0 or n == len(todo):
            cache_p.write_text(json.dumps(cache))
            el = time.time() - t0; log(f'Z3 {n}/{len(todo)}; ETA {el / n * (len(todo) - n) / 60:.0f} min')
    cache_p.write_text(json.dumps({**cache, '_meta': {'observer': [OBS_MODEL, OBS_REV], 'performer': [PERF_MODEL, PERF_REV],
                                                       'device': device, 'dtype': str(dtype), 'direction': 'higher = more human (Hans et al., 2024)'}}))
    log('z3 stage done')


# ---------------------------------------------------------------- final
def stage_final():
    d = out_dir(); rows = all_rows(); _, method = V5._load_method_scores(V5.OUT)
    res = [['held_out', 'method', 'variant', 'AUROC', 'AUROC_lo', 'AUROC_hi', 'AUPRC', 'AUPRC_lo', 'AUPRC_hi', 'n_human', 'n_MT', 'n_stories']]
    pr = [['held_out', 'method_a', 'method_b', 'delta_AUROC', 'lo', 'hi', 'p_two_sided_unadjusted', 'n_boot', 'n_stories']]
    op = [['held_out', 'method', 'rule', 'threshold', 'human_flagged', 'lo', 'hi', 'machine_flagged', 'lo', 'hi', 'n_human', 'n_machine', 'n_stories']]
    zc = [['held_out', 'method', 'train_AUROC_prespecified_direction', 'direction_used', 'test_AUROC', 'test_AUROC_lo', 'test_AUROC_hi', 'n_stories']]
    f1c = d / 'cache' / 'f1v6_fits.json'; fits = json.loads(f1c.read_text()) if f1c.exists() else {}
    z3c = d / 'cache' / 'z3_binoculars_by_sha.json'
    z3 = {k: v['binoculars'] for k, v in json.loads(z3c.read_text()).items() if k != '_meta' and v.get('binoculars') is not None} if z3c.exists() else {}
    seeds = defaultdict(list)
    for t in V4.TR:
        tr, te = loto_sets(rows, t)
        iii = method['iii'].get(f'loto_{t}', {})
        for tag, f in fits.items():
            if f['held_out'] != t: continue
            var = f"{f['kind']}_seed{f['seed']}"
            for part, key in (('full', 'pmachine_full'), ('trunc300', 'pmachine_trunc300')):
                sc = {k: 1 - v for k, v in f[key].items()}; m = metr(sc, te)
                res.append([t, 'F1', f'{var}_{part}', m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], m['AUPRC'], m['AUPRC_lo'], m['AUPRC_hi'], m['n_human'], m['n_MT'], m['n_stories']])
                if part == 'full':
                    if f['kind'] == 'raw': seeds[t].append(m['AUROC'])
                    if iii:
                        p = paired(sc, iii, te); pr.append([t, f'F1_{var}', 'iii', p['delta'], p['lo'], p['hi'], p['p_two_sided'], p['n_boot'], p['n_stories']])
            thr = float(np.percentile(f['train_human_pmachine'], 95)) if f['train_human_pmachine'] else float('nan')
            for rule, th in (('default p_machine>0.5', 0.5), ('training-human 95th percentile', thr)):
                o = oprate(f['pmachine_full'], te, th)
                op.append([t, f'F1_{var}', rule, th, o['human_flagged'], o['human_flagged_lo'], o['human_flagged_hi'],
                           o['machine_flagged'], o['machine_flagged_lo'], o['machine_flagged_hi'], o['n_human'], o['n_machine'], o['n_stories']])
        if z3:
            m = metr(z3, te)
            res.append([t, 'Z3_binoculars', 'prespecified', m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], m['AUPRC'], m['AUPRC_lo'], m['AUPRC_hi'], m['n_human'], m['n_MT'], m['n_stories']])
            if iii:
                p = paired(z3, iii, te); pr.append([t, 'Z3_binoculars', 'iii', p['delta'], p['lo'], p['hi'], p['p_two_sided'], p['n_boot'], p['n_stories']])
            ha, ma, _ = split(z3, tr); tr_au = A1.auroc(*V4._vals(ha, ma, sorted(set(ha) | set(ma)))); sign = 1.0 if tr_au >= 0.5 else -1.0
            mm = metr({k: sign * v for k, v in z3.items()}, te)
            zc.append([t, 'Z3_binoculars', tr_au, 'prespecified' if sign > 0 else 'reversed', mm['AUROC'], mm['AUROC_lo'], mm['AUROC_hi'], mm['n_stories']])
    seedrow = [['held_out', 'n_seeds', 'AUROC_mean', 'AUROC_min', 'AUROC_max']] + [[t, len(v), np.mean(v), min(v), max(v)] for t, v in seeds.items()]
    wcsv('f1_z3_metrics_loto.csv', res); wcsv('paired_vs_iii_loto.csv', pr); wcsv('operating_points_v6.csv', op)
    wcsv('z3_calibrated_direction_loto.csv', zc); wcsv('f1_seed_spread_loto.csv', seedrow)
    lines = ['# v6 summary (exploratory; reviewer-driven checks)', '', 'Files in this folder:']
    lines += [f'- {p.name}' for p in sorted(d.glob('*.csv'))]
    lines += ['', 'F1 LOTO AUROC across seeds (raw text):'] + [f'- {r[0]}: mean {r[2]:.3f}, range {r[3]:.3f}-{r[4]:.3f} (n={r[1]})' for r in seedrow[1:]]
    (d / 'SUMMARY.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    log('final stage done')


def main():
    global SMOKE
    ap = argparse.ArgumentParser(); ap.add_argument('stage', choices=['analysis', 'f1', 'f1b', 'z3', 'final']); ap.add_argument('--smoke', action='store_true'); ap.add_argument('--device', default=None)
    a = ap.parse_args(); SMOKE = a.smoke
    {'analysis': stage_analysis, 'f1': stage_f1, 'f1b': lambda: stage_f1(device=a.device, only=[('normp', SEEDS[0])]), 'z3': stage_z3, 'final': stage_final}[a.stage]()


if __name__ == '__main__':
    main()
