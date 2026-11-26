"""v6d (plan repro/EXPLORATORY_PLAN_v6d.md): true cross-model transfer (train on one generator, test on the other).
Stages: f1 (FT-RoBERTa refits, 2 directions x 5 folds) | final (metrics for all detectors)."""
import argparse, json, math, time, sys
import numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore_v6 as V6
V5, V4 = V6.V5, V6.V4
OTHER = {'openai': 'deepseek', 'deepseek': 'openai'}
SEED = 20261124

def sets(rows, src, fold):
    tgt = OTHER[src]; fold = set(fold)
    tr = [r for r in rows if r['story'] in V4.MAIN and r['story'] not in fold and
          ((r['group'] == 'HUMAN' and r.get('translator') == 'Zhang') or (r['group'] != 'HUMAN' and r['model'] == src and r['system'] in V4.BASE))]
    te = [r for r in rows if r['story'] in fold and
          ((r['group'] == 'HUMAN' and r.get('translator') == 'Zhang') or (r['group'] != 'HUMAN' and r['model'] == tgt))]
    return tr, te

def test_rows(rows, src):
    tgt = OTHER[src]
    return [r for r in rows if r['story'] in V4.MAIN and ((r['group'] == 'HUMAN' and r.get('translator') == 'Zhang') or (r['group'] != 'HUMAN' and r['model'] == tgt))]

def stage_f1(device=None):
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup
    device = device or V5.select_device(); d = V6.out_dir(); rows = V6.all_rows()
    tok = AutoTokenizer.from_pretrained(V5.F1_MODEL, revision=V5.F1_REVISION, local_files_only=True)
    cache_p = d / 'cache' / 'f1v6d_fits.json'
    done = json.loads(cache_p.read_text()) if cache_p.exists() else {}
    folds = V4.FOLDS[:1] if V6.SMOKE else V4.FOLDS
    for src in ('openai', 'deepseek'):
        for fi, fold in enumerate(folds):
            tag = f'{src}-fold{fi}'
            if tag in done: continue
            t0 = time.time(); tr, te = sets(rows, src, fold)
            if V6.SMOKE: tr, te = tr[:12] + [r for r in tr if r['group'] == 'HUMAN'][:2], te[:6] + [r for r in te if r['group'] == 'HUMAN'][:1]
            rng = np.random.default_rng(SEED)
            hb = [(ids, 1) for r in tr if r['group'] == 'HUMAN' for ids in V5.token_blocks(V6.text_of(r), tok)]
            mb = [(ids, 0) for r in tr if r['group'] != 'HUMAN' for ids in V5.token_blocks(V6.text_of(r), tok)]
            cap = 3 * len(hb)
            if len(mb) > cap: mb = [mb[i] for i in sorted(rng.choice(len(mb), cap, replace=False))]
            ex = hb + mb; torch.manual_seed(SEED)
            model = AutoModelForSequenceClassification.from_pretrained(V5.F1_MODEL, revision=V5.F1_REVISION, num_labels=2,
                                                                       ignore_mismatched_sizes=True, local_files_only=True).to(device)
            opt = torch.optim.AdamW(model.parameters(), lr=2e-5, weight_decay=.01)
            epochs = 1 if V6.SMOKE else 3; total = 1 if V6.SMOKE else max(1, math.ceil(len(ex) / 8) * epochs)
            sch = get_linear_schedule_with_warmup(opt, math.ceil(total * .1), total); pad = tok.pad_token_id or 0
            model.train()
            for ep in range(epochs):
                order = rng.permutation(len(ex))
                for j in range(0, len(order), 8):
                    b = [ex[k] for k in order[j:j + 8]]; mx = max(len(z[0]) for z in b)
                    ids = torch.tensor([z[0] + [pad] * (mx - len(z[0])) for z in b], device=device); mask = (ids != pad).long()
                    lab = torch.tensor([z[1] for z in b], device=device); opt.zero_grad()
                    model(input_ids=ids, attention_mask=mask, labels=lab).loss.backward(); opt.step(); sch.step()
                    if V6.SMOKE: break
                if V6.SMOKE: break
            model.eval()
            def pm(text):
                vals, wts = [], []
                for ids in V5.token_blocks(text, tok):
                    with torch.no_grad():
                        vals.append(torch.softmax(model(torch.tensor([ids], device=device)).logits.float(), -1)[0, 0].item())
                    wts.append(max(1, len(tok.decode(ids, skip_special_tokens=True).split())))
                return float(np.average(vals, weights=wts)) if vals else float('nan')
            done[tag] = {'src': src, 'fold': fi, 'device': device, 'human_blocks': len(hb), 'machine_blocks': len(mb),
                         'pmachine': {r['sha']: pm(V6.text_of(r)) for r in te}, 'seconds': round(time.time() - t0)}
            cache_p.write_text(json.dumps(done))
            del model, opt, sch
            import gc; gc.collect()
            if device == 'mps': torch.mps.empty_cache()
            V6.log(f'F1 cross-model {tag} done in {time.time() - t0:.0f}s')
    V6.log('f1 stage done')

def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i]); out = [0.0] * len(ps); run = 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - k) * ps[i])); out[i] = run
    return out

def stage_final():
    d = V6.out_dir(); rows = V6.all_rows(); _, method = V5._load_method_scores(V5.OUT)
    fits = json.loads((d / 'cache' / 'f1v6d_fits.json').read_text())
    res = [['direction', 'method', 'AUROC', 'AUROC_lo', 'AUROC_hi', 'AUPRC', 'AUPRC_lo', 'AUPRC_hi', 'n_human', 'n_MT', 'n_stories']]
    pr = [['direction', 'method', 'delta_AUROC_vs_Hybrid', 'lo', 'hi', 'p_two_sided', 'p_holm', 'n_stories']]
    names = {'Z1a': 'LogLik', 'Z1b': 'LogRank', 'Z2': 'Fast-DetectGPT', 'P2': 'OpenAI-RoBERTa'}
    for src in ('openai', 'deepseek'):
        te = test_rows(rows, src); direction = f'{src}->{OTHER[src]}'
        f1 = {}
        for f in fits.values():
            if f['src'] == src: f1.update({k: 1 - v for k, v in f['pmachine'].items()})
        hy = method['iii'][f'cross_model_{src}']
        sc = {**{names[m]: method[m] for m in names}, 'FT-RoBERTa': f1, 'Hybrid': hy}
        prs = []
        for name, s in sc.items():
            m = V6.metr(s, te)
            res.append([direction, name, m['AUROC'], m['AUROC_lo'], m['AUROC_hi'], m['AUPRC'], m['AUPRC_lo'], m['AUPRC_hi'], m['n_human'], m['n_MT'], m['n_stories']])
            if name != 'Hybrid':
                p = V6.paired(s, hy, te); prs.append([direction, name, p['delta'], p['lo'], p['hi'], p['p_two_sided'], None, p['n_stories']])
        for row, ph in zip(prs, holm([r[5] for r in prs])): row[6] = ph
        pr += prs
    V6.wcsv('cross_model_true.csv', res); V6.wcsv('cross_model_true_paired.csv', pr)
    V6.log('final stage done')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('stage', choices=['f1', 'final']); ap.add_argument('--smoke', action='store_true'); ap.add_argument('--device', default=None)
    a = ap.parse_args(); V6.SMOKE = a.smoke
    stage_f1(a.device) if a.stage == 'f1' else stage_final()
