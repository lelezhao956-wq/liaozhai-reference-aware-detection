#!/usr/bin/env python3
"""v5 staged detector comparison. Current stage: Z1 + Z2."""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
import json
import math
import os
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / 'scripts'))
import explore_v2 as V2  # same v2 fitting/prediction API used by explore_v4
import explore_v4 as V4  # frozen v4 text construction, story inventories, folds and metrics

MODEL = 'Qwen/Qwen2.5-1.5B'
REVISION = '8faed761d45a263340a0528343f099c05c9a4323'
LICENSE = 'Apache-2.0'
P2_MODEL = 'openai-community/roberta-base-openai-detector'
P2_REVISION = '6cba99c003b711c7fe94f8a3aa2be35a792cb6fa'
P2_LICENSE = 'MIT'
F1_MODEL = 'FacebookAI/roberta-base'
F1_REVISION = 'e2da8e2f811d1448a5b465c236feacd80ffbac7b'
F1_LICENSE = 'MIT'
SEED = 20261124
MAX_TOKENS = 1024
OUT = ROOT / 'results_v5'
CACHE = OUT / 'cache'


def select_device():
    import torch
    return 'mps' if torch.backends.mps.is_available() else 'cpu'


def ensure_dirs():
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)


def text_hash(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def input_rows(smoke=False):
    """Use v4's human()/machine() to preserve exact comment-free scope and IDs."""
    rows = []
    if smoke:
        stories = sorted(V4.TR['Zhang'])[:2]
        rows.extend(V4.human('Zhang', s) for s in stories)
        mt = V4.machine(stories, lambda _m: ['S1'])
        rows.extend(mt[:2])
    else:
        for translator, stories in V4.TR.items():
            rows.extend(V4.human(translator, story) for story in stories)
        stories = sorted(set(s for group in V4.TR.values() for s in group))
        rows.extend(V4.machine(stories, V4.ALL_SYS))
    for row in rows:
        row['sha'] = text_hash(row['path'])
        row['translator'] = row.get('translator', '')
    return rows


def sentence_token_chunks(text, tokenizer, limit=MAX_TOKENS):
    """Greedy sentence-boundary chunks; split an overlong single sentence at limit."""
    import spacy
    doc = spacy.blank('en')
    doc.add_pipe('sentencizer')
    enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True,
                    truncation=False, verbose=False)
    ids, offsets = enc['input_ids'], enc['offset_mapping']
    if not ids:
        return []
    spans = []
    for sent in doc(text).sents:
        ix = [i for i, (a, b) in enumerate(offsets)
              if b > sent.start_char and a < sent.end_char]
        if ix:
            spans.append(ids[ix[0]:ix[-1] + 1])
    if not spans:
        spans = [ids]
    chunks, current = [], []
    for sentence in spans:
        pieces = [sentence[i:i + limit] for i in range(0, len(sentence), limit)]
        for piece in pieces:
            if current and len(current) + len(piece) > limit:
                chunks.append(current)
                current = []
            current.extend(piece)
    if current:
        chunks.append(current)
    return chunks


def chunk_weight(token_ids, tokenizer):
    decoded = tokenizer.decode(token_ids, skip_special_tokens=True)
    return max(1, len(decoded.split()))


def score_chunk(token_ids, model, tokenizer, device):
    """One causal forward yields mean log p, mean log-rank and Fast-DetectGPT."""
    import torch
    if len(token_ids) < 2:
        return None
    x = torch.tensor([token_ids], dtype=torch.long, device=device)
    with torch.no_grad():
        logits = model(x).logits[0, :-1, :].float()
        target = x[0, 1:]
        logp = torch.log_softmax(logits, dim=-1)
        chosen = logp.gather(1, target.unsqueeze(1)).squeeze(1)
        rank = (logits > logits.gather(1, target.unsqueeze(1))).sum(-1).float() + 1.0
        probs = torch.exp(logp)
        mu_t = (probs * logp).sum(-1)
        var_t = (probs * logp.square()).sum(-1) - mu_t.square()
        criterion = (chosen.sum() - mu_t.sum()) / torch.sqrt(var_t.sum().clamp_min(1e-24))
        return (float(chosen.mean()), float(torch.log(rank).mean()), float(criterion))


def score_text(path, tokenizer, model, device):
    text = Path(path).read_text(encoding='utf-8')
    chunks = sentence_token_chunks(text, tokenizer, MAX_TOKENS)
    vals, weights = [], []
    for ids in chunks:
        result = score_chunk(ids, model, tokenizer, device)
        if result is not None:
            vals.append(result)
            weights.append(chunk_weight(ids, tokenizer))
    if not vals:
        return {'z1_mean_logprob': None, 'z1_mean_logrank': None,
                'z2_fast_detect_gpt': None, 'n_chunks': 0, 'n_words': 0}
    avg = np.average(np.asarray(vals, dtype=float), axis=0, weights=weights)
    return {'z1_mean_logprob': float(avg[0]),
            'z1_mean_logrank': float(avg[1]),
            'z2_fast_detect_gpt': float(avg[2]),
            'n_chunks': len(vals), 'n_words': int(sum(weights))}


def token_blocks(text, tokenizer, limit=512):
    # 510 payload tokens plus RoBERTa's two special tokens = max length 512.
    chunks = sentence_token_chunks(text, tokenizer, limit - tokenizer.num_special_tokens_to_add(False))
    return [tokenizer.build_inputs_with_special_tokens(ids) for ids in chunks if ids]


def machine_label_index(id2label):
    labels = {int(k): str(v) for k, v in id2label.items()}
    matches = [i for i, name in labels.items()
               if any(x in name.lower() for x in ('fake', 'machine', 'chatgpt', 'generated', 'artificial', 'bot'))]
    if len(matches) != 1:
        raise ValueError(f'Cannot uniquely identify machine label from id2label={labels}')
    return matches[0], labels


def p2(device=None, out_dir=None, smoke=False):
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    device = device or select_device(); out_dir = Path(out_dir or OUT); cache_dir = out_dir / 'cache'
    cache_dir.mkdir(parents=True, exist_ok=True); out_dir.mkdir(parents=True, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(P2_MODEL, revision=P2_REVISION, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        P2_MODEL, revision=P2_REVISION, local_files_only=True).to(device).eval()
    idx, labels = machine_label_index(model.config.id2label)
    rows = input_rows(smoke=smoke); cp = cache_dir / 'p2_by_sha.json'
    scores = json.loads(cp.read_text()) if cp.exists() else {}
    for i, row in enumerate(rows, 1):
        if row['sha'] in scores: continue
        vals=[]; weights=[]
        for ids in token_blocks(row['path'].read_text(encoding='utf-8'), tok):
            x=torch.tensor([ids],dtype=torch.long,device=device)
            with torch.no_grad(): p=torch.softmax(model(x).logits.float(),-1)[0,idx].item()
            vals.append(p); weights.append(max(1,len(tok.decode(ids,skip_special_tokens=True).split())))
        scores[row['sha']]={'p_machine':float(np.average(vals,weights=weights)) if vals else float('nan')}
        if i%25==0: cp.write_text(json.dumps(scores))
    cp.write_text(json.dumps(scores))
    import csv
    with (out_dir/'p2_scores.csv').open('w',newline='',encoding='utf-8') as f:
        fields=['text_id','system','translator','p_machine','device']; w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for row in rows:
            sysname='HUMAN' if row['group']=='HUMAN' else f"{row['model']}/{row['system']}/run{row['run']}"
            w.writerow({'text_id':row['story'],'system':sysname,'translator':row.get('translator',''),
                        'p_machine':scores[row['sha']]['p_machine'],'device':device})
    (out_dir/'p2_metadata.json').write_text(json.dumps({'model':P2_MODEL,'revision':P2_REVISION,'license':P2_LICENSE,
        'device':device,'labels':labels,'machine_label':labels[idx],'machine_label_id':idx},indent=2))


def _v4_items(smoke=False):
    rows=input_rows(smoke=smoke)
    return rows


def _build_feature_embedding(items):
    feats=V4.feats(items); embs=V4.embs(items)
    return feats,embs


def iii_predictions(smoke=False):
    """Reuse v2 design/fit and v4 scope construction; serialize P(human) by condition/hash."""
    if smoke:
        return {'smoke':{'h1':.85,'h2':.75,'m1':.25,'m2':.15}}
    items=[V4.human('Zhang',s) for s in V4.MAIN]+V4.machine(V4.MAIN,V4.ALL_SYS)
    feats,embs=_build_feature_embedding(items)
    main=V2.cv_predict(items,feats,embs,'iii',lambda it: it['group']=='HUMAN' or it['system'] in V2.BASE,
                       stories=V4.MAIN,folds=V4.FOLDS)
    out={'same_reference':{items[i]['sha']:float(p) for i,p in main.items()}}
    for model in V2.MODELS:
        pred=V2.cv_predict(items,feats,embs,'iii',lambda it,m=model:it['group']=='HUMAN' or (it['model']==m and it['system'] in V2.BASE),
                           stories=V4.MAIN,folds=V4.FOLDS)
        out[f'cross_model_{model}']={items[i]['sha']:float(p) for i,p in pred.items()}
    strat=V2.cv_predict(items,feats,embs,'iii',lambda it:it['group']=='HUMAN' or it['system']=='S1',
                        stories=V4.MAIN,folds=V4.FOLDS)
    out['strategy']={items[i]['sha']:float(p) for i,p in strat.items()}
    # Cross-translator and leave-one-translator predictions follow the frozen v4 splits.
    train_all=[V4.human('Zhang',s) for s in V4.MAIN]+V4.machine(V4.MAIN,V4.BASE_SYS)
    tests={t:[V4.human(t,s) for s in ss]+V4.machine(ss,V4.ALL_SYS) for t,ss in V4.TR.items()}
    all_items=train_all+sum(tests.values(),[]); fx,ex=_build_feature_embedding(all_items)
    for t,te_items in tests.items():
        pos={};
        for fold in V4.FOLDS:
            tr=[it for it in train_all if it['story'] not in fold]
            te=[it for it in te_items if it['story'] in fold]
            if not te: continue
            _,_,_,pp=V2.fit_predict(tr,te,fx,ex,'iii')
            for it,p in zip(te,pp): pos[it['sha']]=float(p)
        external=[it for it in te_items if it['story'] not in V4.MAIN]
        if external:
            _,_,_,pp=V2.fit_predict(train_all,external,fx,ex,'iii')
            for it,p in zip(external,pp): pos[it['sha']]=float(p)
        out[f'cross_translator_{t}']=pos
    for target in V4.TR:
        train_stories=sorted({s for t,ss in V4.TR.items() if t!=target for s in ss}-set(V4.TR[target]))
        tr=[V4.human(t,s) for t,ss in V4.TR.items() if t!=target for s in ss if s in train_stories]
        tr+=V4.machine(train_stories,V4.BASE_SYS)
        te=[V4.human(target,s) for s in V4.TR[target]]+V4.machine(V4.TR[target],V4.ALL_SYS)
        fx,ex=_build_feature_embedding(tr+te)
        _,_,_,pp=V2.fit_predict(tr,te,fx,ex,'iii')
        out[f'loto_{target}']={it['sha']:float(p) for it,p in zip(te,pp)}
    return out


def iii(device=None, out_dir=None, smoke=False):
    out_dir=Path(out_dir or OUT);out_dir.mkdir(parents=True,exist_ok=True)
    preds=iii_predictions(smoke)
    (out_dir/'iii_predictions.json').write_text(json.dumps({'device':device or select_device(),
      'embedding_model':V4.A1.MPNET,'embedding_model_license':'Apache-2.0',
      'classifier':'L2 logistic regression, C=1, class_weight=balanced',
      'seed':SEED,'predictions':preds}))
    (out_dir/'iii_summary.md').write_text('Hybrid detector (iii) predictions saved; partitions and feature/embedding design reused from v2/v4.\n')


def _metrics(human, machine, stories):
    from sklearn.metrics import average_precision_score
    hs={s:[human[r['sha']] for r in records if r['story']==s and r['group']=='HUMAN' and r['sha'] in human] for s in stories}
    ms={s:[machine[r['sha']] for r in records if r['story']==s and r['group']!='HUMAN' and r['sha'] in machine] for s in stories}
    return V4.metrics_ci(hs,ms,stories)


def _load_method_scores(out_dir):
    import csv
    rows=input_rows(False); method={m:{} for m in ('Z1a','Z1b','Z2','P2','F1','iii')}
    # Read each cache once; translate raw scores to human-positive evaluation direction.
    cache=json.loads((out_dir/'cache'/'z12_scores_by_sha.json').read_text())
    p2cache=json.loads((out_dir/'cache'/'p2_by_sha.json').read_text())
    for r in rows:
        sha=r['sha']
        if sha in cache:
            q=cache[sha]; method['Z1a'][sha]=-float(q['z1_mean_logprob']);method['Z1b'][sha]=float(q['z1_mean_logrank']);method['Z2'][sha]=-float(q['z2_fast_detect_gpt'])
        if sha in p2cache:method['P2'][sha]=1-float(p2cache[sha]['p_machine'])
    f1data=json.loads((out_dir/'f1_predictions.json').read_text())['predictions_machine_probability']
    for cond,values in f1data.items():method['F1'][cond]={k:1-float(v) for k,v in values.items()}
    idata=json.loads((out_dir/'iii_predictions.json').read_text())['predictions']
    for cond,values in idata.items():method['iii'][cond]=values
    return rows,method


def _conditions(rows):
    stories=sorted(V4.MAIN); out={'same_reference':rows_for(rows,lambda r:r['story'] in V4.MAIN and (r['group']!='HUMAN' or r.get('translator')=='Zhang'))}
    for model in V4.MODELS:
        out[f'cross_model_{model}']=rows_for(rows,lambda r:r['story'] in V4.MAIN and ((r['group']=='HUMAN' and r.get('translator')=='Zhang') or (r['group']!='HUMAN' and r['model']==model)))
    systems=sorted(set(s for m in V4.SYS.values() for s in m if s!='S1'))
    for system in systems:
        out[f'cross_strategy_{system}']=rows_for(rows,lambda r:r['story'] in V4.MAIN and ((r['group']=='HUMAN' and r.get('translator')=='Zhang') or (r['group']!='HUMAN' and r['system']==system)))
    for translator,ss in V4.TR.items():
        out[f'cross_translator_{translator}']=rows_for(rows,lambda r:r['story'] in ss and ((r['group']=='HUMAN' and r.get('translator')==translator) or r['group']!='HUMAN'))
        out[f'loto_{translator}']=out[f'cross_translator_{translator}']
    return out


def rows_for(rows,fn):return [r for r in rows if fn(r)]


def _prediction_for(method,condition,sha):
    if method in ('Z1a','Z1b','Z2','P2'):
        return SCORES.get(method,{}).get(sha)
    c=SCORES.get(method,{})
    if condition.startswith('cross_strategy_'):condition='cross_strategy'
    return c.get(condition,{}).get(sha)


def compare(out_dir=None,smoke=False):
    global SCORES,records
    out_dir=Path(out_dir or OUT);out_dir.mkdir(parents=True,exist_ok=True)
    if smoke:
        records=[{'story':'smoke','group':'HUMAN','sha':'h1','translator':'T1'}, {'story':'smoke','group':'HUMAN','sha':'h2','translator':'T2'},
                 {'story':'smoke','group':'MT','sha':'m1','translator':''}, {'story':'smoke','group':'MT','sha':'m2','translator':''}]
        SCORES={'Z1a':{'h1':.9,'h2':.8,'m1':.2,'m2':.1},'Z1b':{'h1':.85,'h2':.75,'m1':.25,'m2':.15},'Z2':{'h1':.82,'h2':.72,'m1':.28,'m2':.18},
                'P2':{'h1':.8,'h2':.7,'m1':.3,'m2':.2},'F1':{'smoke':{'h1':.8,'h2':.7,'m1':.3,'m2':.2}},'iii':{'smoke':{'h1':.9,'h2':.8,'m1':.2,'m2':.1}}}
        conditions={'smoke':records}
    else:
        records,SCORES=_load_method_scores(out_dir);conditions=_conditions(records)
    import csv
    from sklearn.metrics import average_precision_score
    metric_rows=[];delta_rows=[];verdict_inputs={}
    methods=('Z1a','Z1b','Z2','P2','F1','iii')
    for cond,items in conditions.items():
        stories=sorted(set(r['story'] for r in items));
        if not stories:continue
        for method in methods:
            h={};m={}
            for r in items:
                v=_prediction_for(method,cond,r['sha'])
                if v is None:continue
                (h if r['group']=='HUMAN' else m).setdefault(r['story'],[]).append(float(v))
            if not any(h.values()) or not any(m.values()):continue
            res=V4.metrics_ci(h,m,stories);metric_rows.append({'condition':cond,'method':method,**res})
            if cond in ('same_reference','cross_translator_Mair','cross_translator_Minford','cross_translator_Giles'):
                verdict_inputs[(cond,method)]=res
        if not any(r['condition']==cond and r['method']=='iii' for r in metric_rows):continue
        # Paired story bootstrap using exactly the same sampled stories for both methods.
        iii_h={s:[_prediction_for('iii',cond,r['sha']) for r in items if r['story']==s and r['group']=='HUMAN' and _prediction_for('iii',cond,r['sha']) is not None] for s in stories}
        iii_m={s:[_prediction_for('iii',cond,r['sha']) for r in items if r['story']==s and r['group']!='HUMAN' and _prediction_for('iii',cond,r['sha']) is not None] for s in stories}
        pvals=[]; local=[]
        for method in ('Z1a','Z1b','Z2','P2','F1'):
            mh={s:[_prediction_for(method,cond,r['sha']) for r in items if r['story']==s and r['group']=='HUMAN' and _prediction_for(method,cond,r['sha']) is not None] for s in stories}
            mm={s:[_prediction_for(method,cond,r['sha']) for r in items if r['story']==s and r['group']!='HUMAN' and _prediction_for(method,cond,r['sha']) is not None] for s in stories}
            if not any(mh.values()) or not any(mm.values()):continue
            delta=[]
            for sample in V4.boot(stories):
                ss=[stories[k] for k in sample]
                delta.append(V4.A1.auroc(np.array([v for s in ss for v in mh[s]]),np.array([v for s in ss for v in mm[s]]))-
                             V4.A1.auroc(np.array([v for s in ss for v in iii_h[s]]),np.array([v for s in ss for v in iii_m[s]])))
            point=next((r['AUROC'] for r in metric_rows if r['condition']==cond and r['method']==method),float('nan'))-next((r['AUROC'] for r in metric_rows if r['condition']==cond and r['method']=='iii'),float('nan'))
            p=min(1.,2*min(np.mean(np.array(delta)>=0),np.mean(np.array(delta)<=0)))
            local.append((method,point,float(np.percentile(delta,2.5)),float(np.percentile(delta,97.5)),float(p)))
        # Holm step-down correction within condition.
        ordered=sorted(range(len(local)),key=lambda k:local[k][4]); adj=[1.]*len(local); running=0.
        for rank,k in enumerate(ordered):running=max(running,min(1.,(len(local)-rank)*local[k][4]));adj[k]=running
        for (method,point,lo,hi,p),pa in zip(local,adj):delta_rows.append({'condition':cond,'method':method,'delta_AUROC_method_minus_iii':point,'CI_lo':lo,'CI_hi':hi,'p':p,'p_holm':pa})
    with (out_dir/'metrics.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=sorted({k for r in metric_rows for k in r}));w.writeheader();w.writerows(metric_rows)
    with (out_dir/'delta_auroc.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['condition','method','delta_AUROC_method_minus_iii','CI_lo','CI_hi','p','p_holm']);w.writeheader();w.writerows(delta_rows)
    if smoke:
        verdict={'iii_superior_all_modern':False,'zero_shot_giles_at_least_075':False,'all_methods_giles_below_075':False,'smoke_only':True}
    else:
        required=['same_reference','cross_translator_Mair','cross_translator_Minford']
        decision1=all(any(r['condition']==c and r['method']==m and r['CI_hi']<0 for r in delta_rows) for c in required for m in ('Z1a','Z1b','Z2','P2','F1'))
        giles={r['method']:r['AUROC'] for r in metric_rows if r['condition']=='cross_translator_Giles'}
        decision2=any(giles.get(m,-1)>=.75 for m in ('Z1a','Z1b','Z2'))
        decision3=all(giles.get(m,1)<.75 for m in ('Z1a','Z1b','Z2','P2','F1','iii'))
        verdict={'iii_superior_all_modern':decision1,'zero_shot_giles_at_least_075':decision2,'all_methods_giles_below_075':decision3,'giles_AUROC':giles}
    (out_dir/'verdicts.json').write_text(json.dumps(verdict,indent=2))
    (out_dir/'SUMMARY.md').write_text('# v5 detector comparison\n\n'+json.dumps(verdict,indent=2)+'\n')


def figures(out_dir=None,smoke=False):
    os.environ.setdefault('MPLCONFIGDIR',str((Path(out_dir or OUT)/'cache'/'mplconfig')))
    import csv,matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    out_dir=Path(out_dir or OUT);dest=out_dir/'figures';dest.mkdir(parents=True,exist_ok=True)
    rows=list(csv.DictReader((out_dir/'metrics.csv').open(encoding='utf-8')))
    ds=list(csv.DictReader((out_dir/'delta_auroc.csv').open(encoding='utf-8')))
    colors=['#0072B2','#E69F00','#009E73','#D55E00','#CC79A7']
    methods=['Z1a','Z1b','Z2','P2','F1','iii'];conds=sorted(set(r['condition'] for r in rows))
    mat=np.full((len(methods),len(conds)),np.nan)
    for r in rows:mat[methods.index(r['method']),conds.index(r['condition'])]=float(r['AUROC'])
    from matplotlib.colors import LinearSegmentedColormap
    oi=['#E69F00','#F0E442','#009E73','#56B4E9','#0072B2','#D55E00','#CC79A7']
    cm=LinearSegmentedColormap.from_list('okabe_ito_v5',oi,N=256)
    fig,ax=plt.subplots(figsize=(max(8,len(conds)*.65),3.8));im=ax.imshow(mat,vmin=0,vmax=1,cmap=cm,aspect='auto')
    ax.set_yticks(range(len(methods)),methods);ax.set_xticks(range(len(conds)),conds,rotation=55,ha='right');ax.set_title('AUROC by detector and test condition');fig.colorbar(im,ax=ax,label='AUROC',ticks=[0,.5,.75,1])
    fig.tight_layout();fig.savefig(dest/'auroc_heatmap.pdf');fig.savefig(dest/'auroc_heatmap.png',dpi=300);plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4));labels=[f"{r['condition']} / {r['method']}" for r in ds];y=np.arange(len(ds))
    ax.errorbar([float(r['delta_AUROC_method_minus_iii']) for r in ds],y,
      xerr=[[float(r['delta_AUROC_method_minus_iii'])-float(r['CI_lo']) for r in ds],[float(r['CI_hi'])-float(r['delta_AUROC_method_minus_iii']) for r in ds]],fmt='o',color=colors[0])
    ax.axvline(0,color='black',lw=.8);ax.set_yticks(y,labels,fontsize=6);ax.set_xlabel('AUROC(method) − AUROC(iii)');ax.set_title('Paired AUROC differences with 95% story bootstrap CI')
    fig.tight_layout();fig.savefig(dest/'delta_auroc_forest.pdf');fig.savefig(dest/'delta_auroc_forest.png',dpi=300);plt.close(fig)
    # Distribution panel from zero-shot output scores by human translator and machine.
    if smoke: data={'Human 1':[.8,.7],'Human 2':[.75,.65],'Human 3':[.7,.6],'Human 4':[.65,.55],'Machine':[.3,.2]}
    else:
        zz=json.loads((out_dir/'cache'/'z12_scores_by_sha.json').read_text());rr=input_rows(False);data=defaultdict(list)
        for r in rr:
            v=zz.get(r['sha'],{}).get('z1_mean_logprob')
            if v is not None:data[r.get('translator') or 'Machine'].append(v)
    fig,ax=plt.subplots(figsize=(7,4));names=list(data);ax.boxplot([data[n] for n in names],tick_labels=names,patch_artist=True,boxprops={'facecolor':colors[0]})
    ax.set_ylabel('Mean token log probability');ax.set_title('Zero-shot score distributions');fig.tight_layout();fig.savefig(dest/'zero_shot_distributions.pdf');fig.savefig(dest/'zero_shot_distributions.png',dpi=300);plt.close(fig)


def checkpoint(out_dir=None,smoke=False):
    out_dir=Path(out_dir or OUT);out_dir.mkdir(parents=True,exist_ok=True)
    import subprocess
    planhash='7fe709a';add1='5c5f732';add2='1ad9f07'
    tracked=subprocess.run(['git','-C',str(ROOT),'ls-files','results_v5/cache'],capture_output=True,text=True,check=True).stdout.strip()
    commit_times=[]
    for ref in (planhash,add1,add2):
        res=subprocess.run(['git','-C',str(ROOT),'show','-s','--format=%ct',ref],capture_output=True,text=True)
        if res.returncode:raise RuntimeError(f'Missing required plan commit {ref}')
        commit_times.append(int(res.stdout.strip()))
    log=ROOT/'logs/v5_z12.log';first_score_time=int(getattr(log.stat(),'st_birthtime',log.stat().st_ctime)) if log.exists() else int(time.time())
    meta1=json.loads((out_dir/'z12_metadata.json').read_text()) if (out_dir/'z12_metadata.json').exists() else {}
    meta2=json.loads((out_dir/'p2_metadata.json').read_text()) if (out_dir/'p2_metadata.json').exists() else {}
    fmeta=json.loads((out_dir/'f1_predictions.json').read_text()) if (out_dir/'f1_predictions.json').exists() else {}
    imeta=json.loads((out_dir/'iii_predictions.json').read_text()) if (out_dir/'iii_predictions.json').exists() else {}
    modelmeta=bool(meta1.get('revision')==REVISION and meta1.get('license')==LICENSE and
       meta2.get('revision')==P2_REVISION and meta2.get('license')==P2_LICENSE and
       fmeta.get('revision')==F1_REVISION and fmeta.get('license')==F1_LICENSE and
       bool(imeta.get('embedding_model')) and imeta.get('embedding_model_license')=='Apache-2.0')
    checks={'plan_and_addenda_precede_scoring':max(commit_times)<first_score_time,'z12_output':(out_dir/'z12_scores.csv').exists(),
       'p2_output':(out_dir/'p2_scores.csv').exists(),'f1_output':(out_dir/'f1_predictions.json').exists(),
       'iii_output':(out_dir/'iii_predictions.json').exists(),'comparison_output':(out_dir/'metrics.csv').exists(),
       'verdicts_output':(out_dir/'verdicts.json').exists(),'figures_output':len(list((out_dir/'figures').glob('*.png')))>=3,
       'model_revisions_and_licenses_recorded':modelmeta,'cache_untracked':not bool(tracked),'smoke_only':smoke,
       'commits':{'plan':planhash,'addendum1':add1,'addendum2':add2}}
    checks['device_recorded']=all((out_dir/n).exists() for n in ('z12_metadata.json','p2_metadata.json','f1_predictions.json','iii_predictions.json'))
    checks['devices']={'z12':meta1.get('device'),'p2':meta2.get('device'),'f1':fmeta.get('device'),'iii':imeta.get('device')}
    checks['passed']=all(checks[k] for k in ('plan_and_addenda_precede_scoring','z12_output','p2_output','f1_output','iii_output','comparison_output','verdicts_output','figures_output','model_revisions_and_licenses_recorded','cache_untracked','device_recorded'))
    qdir=(out_dir/'qc') if smoke else (ROOT/'qc')
    qdir.mkdir(exist_ok=True)
    (qdir/'checkpoint_v5.md').write_text('# v5 checkpoint\n\n'+json.dumps(checks,indent=2)+'\n')
    return checks


def f1(device=None,out_dir=None,smoke=False):
    """Story-held-out RoBERTa fits matching the v4 (iii) split families."""
    import torch
    from transformers import AutoTokenizer,AutoModelForSequenceClassification,get_linear_schedule_with_warmup
    device=device or select_device();out_dir=Path(out_dir or OUT);out_dir.mkdir(parents=True,exist_ok=True)
    tok=AutoTokenizer.from_pretrained(F1_MODEL,revision=F1_REVISION,local_files_only=True)
    allrows=input_rows(smoke=smoke);preds={};fit_meta=[]
    fit_cache=out_dir/'cache'/'f1_completed_fits.json';fit_cache.parent.mkdir(parents=True,exist_ok=True)
    completed=json.loads(fit_cache.read_text()) if fit_cache.exists() else {}
    def fit_and_predict(train_rows, test_groups, tag, one_step=False):
        if tag in completed:
            meta=completed[tag]['metadata'];fit_meta.append(meta)
            for cond,vals in completed[tag]['predictions'].items():preds.setdefault(cond,{}).update(vals)
            return
        rng=np.random.default_rng(SEED); human=[r for r in train_rows if r['group']=='HUMAN']; mt=[r for r in train_rows if r['group']!='HUMAN']
        hblocks=[(ids,1) for r in human for ids in token_blocks(r['path'].read_text(encoding='utf-8'),tok)]
        mblocks=[(ids,0) for r in mt for ids in token_blocks(r['path'].read_text(encoding='utf-8'),tok)]
        cap=3*len(hblocks)
        if len(mblocks)>cap:mblocks=[mblocks[i] for i in sorted(rng.choice(len(mblocks),cap,replace=False))]
        examples=hblocks+mblocks
        if not examples:raise RuntimeError(f'No F1 training blocks for {tag}')
        torch.manual_seed(SEED)
        model=AutoModelForSequenceClassification.from_pretrained(F1_MODEL,revision=F1_REVISION,num_labels=2,
             ignore_mismatched_sizes=True,local_files_only=True).to(device)
        opt=torch.optim.AdamW(model.parameters(),lr=2e-5,weight_decay=.01)
        epochs=1 if one_step else 3; total=1 if one_step else max(1,math.ceil(len(examples)/8)*epochs)
        sched=get_linear_schedule_with_warmup(opt,math.ceil(total*.1),total);done=0
        for ep in range(epochs):
            order=rng.permutation(len(examples))
            for j in range(0,len(order),8):
                batch=[examples[k] for k in order[j:j+8]];mx=max(len(z[0]) for z in batch); pad=tok.pad_token_id or 0
                ids=torch.tensor([z[0]+[pad]*(mx-len(z[0])) for z in batch],device=device); mask=(ids!=pad).long()
                labels=torch.tensor([z[1] for z in batch],device=device);opt.zero_grad()
                loss=model(input_ids=ids,attention_mask=mask,labels=labels).loss;loss.backward();opt.step();sched.step();done+=1
                if one_step:break
            if one_step:break
        model.eval()
        for cond,testrows in test_groups.items():
            dest=preds.setdefault(cond,{})
            for r in testrows:
                vals=[];weights=[]
                for ids in token_blocks(r['path'].read_text(encoding='utf-8'),tok):
                    x=torch.tensor([ids],device=device)
                    with torch.no_grad():pm=torch.softmax(model(x).logits.float(),-1)[0,0].item()
                    vals.append(pm);weights.append(max(1,len(tok.decode(ids,skip_special_tokens=True).split())))
                dest[r['sha']]=float(np.average(vals,weights=weights)) if vals else float('nan')
        meta={'fit':tag,'train_stories':len(set(r['story'] for r in train_rows)),
              'train_human_texts':len(human),'train_MT_texts':len(mt),'optimizer_steps':done,
              'machine_blocks':len(mblocks),'human_blocks':len(hblocks)}
        fit_meta.append(meta)
        completed[tag]={'metadata':meta,'predictions':{cond:{r['sha']:preds[cond][r['sha']] for r in te if r['sha'] in preds[cond]} for cond,te in test_groups.items()}}
        fit_cache.write_text(json.dumps(completed))
        del model,opt,sched
        import gc;gc.collect()
        if device=='mps':torch.mps.empty_cache()
    if smoke:
        human=[r for r in allrows if r['group']=='HUMAN'][:2]; machine=[r for r in allrows if r['group']!='HUMAN'][:2]
        train=human+machine;fit_and_predict(train,{'smoke':train},'smoke',True)
    else:
        zhang=[r for r in allrows if r['group']=='HUMAN' and r.get('translator')=='Zhang']
        mt=[r for r in allrows if r['group']!='HUMAN']
        # Main five folds. These five fitted models are also reused for translator tests.
        main_models={}
        for fi,fold in enumerate(V4.FOLDS):
            fold=set(fold);train=[r for r in zhang+mt if r['story'] not in fold and (r['group']=='HUMAN' or r['system'] in V4.BASE)]
            main_test=[r for r in zhang+mt if r['story'] in fold]
            groups={'same_reference':main_test}
            for translator in ('Mair','Minford','Giles'):
                trrows=[r for r in allrows if (r['group']=='HUMAN' and r.get('translator')==translator and r['story'] in fold) or (r['group']!='HUMAN' and r['story'] in fold)]
                groups[f'cross_translator_{translator}']=trrows
            fit_and_predict(train,groups,f'main-fold-{fi}');
        for src in V4.MODELS:
            smt=[r for r in mt if r['model']==src]
            for fi,fold in enumerate(V4.FOLDS):
                fold=set(fold);train=[r for r in zhang+smt if r['story'] not in fold and (r['group']=='HUMAN' or r['system'] in V4.BASE)]
                te=[r for r in zhang+smt if r['story'] in fold]
                fit_and_predict(train,{f'cross_model_{src}':te},f'cross-model-{src}-{fi}')
        for fi,fold in enumerate(V4.FOLDS):
            fold=set(fold);train=[r for r in zhang+mt if r['story'] not in fold and (r['group']=='HUMAN' or r['system']=='S1')]
            te=[r for r in zhang+mt if r['story'] in fold]
            fit_and_predict(train,{'cross_strategy':te},f'cross-strategy-{fi}')
        # Mair's eight v1.1 stories lie outside the main corpus: one full-main model.
        external=[r for r in allrows if r['story'] not in V4.MAIN and ((r['group']=='HUMAN' and r.get('translator')=='Mair') or r['group']!='HUMAN')]
        train=[r for r in zhang+mt if r['story'] in V4.MAIN and (r['group']=='HUMAN' or r['system'] in V4.BASE)]
        if external:fit_and_predict(train,{'cross_translator_Mair':external},'mair-external-full-main')
        # Leave-one-translator-out: same story-disjoint construction as v4.
        for target,stories in V4.TR.items():
            train_stories=sorted({s for t,ss in V4.TR.items() if t!=target for s in ss}-set(stories))
            train=[r for r in allrows if r['story'] in train_stories and ((r['group']=='HUMAN' and r.get('translator')!=target) or (r['group']!='HUMAN' and r['system'] in V4.BASE))]
            test=[r for r in allrows if r['story'] in stories and ((r['group']=='HUMAN' and r.get('translator')==target) or r['group']!='HUMAN')]
            fit_and_predict(train,{f'loto_{target}':test},f'loto-{target}')
    (out_dir/'f1_predictions.json').write_text(json.dumps({'device':device,'model':F1_MODEL,'revision':F1_REVISION,'license':F1_LICENSE,
      'epochs':1 if smoke else 3,'learning_rate':2e-5,'batch_size':8,'warmup_ratio':.1,'seed':SEED,'machine_training_cap':3,
      'test_sampling':False,'fit_metadata':fit_meta,'predictions_machine_probability':preds}))
    (out_dir/'f1_summary.md').write_text(f'F1 completed; device={device}; fitted models={len(fit_meta)}; smoke={smoke}.\n')


def z12(device=None, out_dir=None, smoke=False):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    device = device or select_device()
    out_dir = Path(out_dir) if out_dir else OUT
    cache_dir = out_dir / 'cache'
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(SEED)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION,
                                               local_files_only=True)
    dtype = torch.float16 if device == 'mps' else torch.float32
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=REVISION, local_files_only=True, torch_dtype=dtype
    ).to(device).eval()
    records = input_rows(smoke=smoke)
    cache_path = cache_dir / 'z12_scores_by_sha.json'
    scores = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    start = time.time()
    for i, row in enumerate(records, 1):
        sha = row['sha']
        if sha not in scores:
            scores[sha] = score_text(row['path'], tokenizer, model, device)
            if i % 10 == 0:
                cache_path.write_text(json.dumps(scores, ensure_ascii=False))
    cache_path.write_text(json.dumps(scores, ensure_ascii=False))
    output = out_dir / 'z12_scores.csv'
    fields = ['text_id', 'system', 'translator', 'model', 'revision', 'device',
              'z1_mean_logprob', 'z1_mean_logrank', 'z2_fast_detect_gpt',
              'n_chunks', 'n_words']
    import csv
    with output.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in records:
            sc = scores[row['sha']]
            system = (row.get('system') or 'HUMAN')
            if row.get('group') != 'HUMAN':
                system = f"{row.get('model','')}/{system}/run{row.get('run','')}"
            writer.writerow({'text_id': row['story'], 'system': system,
                             'translator': row.get('translator') or '',
                             'model': MODEL, 'revision': REVISION, 'device': device,
                             **sc})
    meta = {'stage': 'z12', 'model': MODEL, 'revision': REVISION,
            'license': LICENSE, 'device': device, 'seed': SEED,
            'chunk_tokens_max': MAX_TOKENS, 'score_direction': {
                'mean_logprob': 'higher = more machine-like',
                'mean_logrank': 'higher = more human-like; human-oriented as preregistered',
                'fast_detect_gpt': 'higher = more machine-like'},
            'method': 'single causal forward; Fast-DetectGPT analytic criterion; scoring and sampling model identical',
            'n_text_rows': len(records), 'n_unique_content_hashes': len(scores),
            'elapsed_seconds': round(time.time() - start, 2)}
    (out_dir / 'z12_metadata.json').write_text(json.dumps(meta, indent=2))
    return output


def smoke_rest():
    """CPU smoke of remaining stages; fake scores for compare; no project outputs."""
    tmp=Path(tempfile.mkdtemp(prefix='v5-rest-smoke-'))
    try:
        sm_rows=input_rows(smoke=True);(tmp/'cache').mkdir(parents=True,exist_ok=True)
        mock={r['sha']:{'z1_mean_logprob':-2.1-i*.1,'z1_mean_logrank':3.1+i*.1,
            'z2_fast_detect_gpt':.15+i*.03,'n_chunks':1,'n_words':8} for i,r in enumerate(sm_rows)}
        (tmp/'cache'/'z12_scores_by_sha.json').write_text(json.dumps(mock))
        import csv
        with (tmp/'z12_scores.csv').open('w',newline='',encoding='utf-8') as f:
            fields=['text_id','system','translator','model','revision','device','z1_mean_logprob','z1_mean_logrank','z2_fast_detect_gpt','n_chunks','n_words']
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
            for i,r in enumerate(sm_rows):
                w.writerow({'text_id':r['story'],'system':r.get('system') or 'HUMAN','translator':r.get('translator',''),
                    'model':MODEL,'revision':REVISION,'device':'cpu',**mock[r['sha']]})
        (tmp/'z12_metadata.json').write_text(json.dumps({'model':MODEL,'revision':REVISION,'license':LICENSE,'device':'cpu'}))
        # p2 performs real local inference on exactly two human and two machine texts.
        p2(device='cpu',out_dir=tmp,smoke=True)
        f1(device='cpu',out_dir=tmp,smoke=True)  # one optimizer step
        iii(device='cpu',out_dir=tmp,smoke=True)
        compare(out_dir=tmp,smoke=True)
        figures(out_dir=tmp,smoke=True)
        ck=checkpoint(out_dir=tmp,smoke=True)
        assert (tmp/'p2_scores.csv').exists() and (tmp/'f1_predictions.json').exists()
        assert (tmp/'metrics.csv').exists() and len(list((tmp/'figures').glob('*.png')))>=3
        assert (tmp/'qc/checkpoint_v5.md').exists()
        assert ck.get('passed') is True
        print('SMOKE_OK: p2, f1 (one step), iii, compare (fake), figures, checkpoint; temp results removed')
    finally:shutil.rmtree(tmp,ignore_errors=True)


def smoke_downstream():
    """Smoke only iii/compare/figures/checkpoint; prior-stage scores are fake and temporary."""
    tmp=Path(tempfile.mkdtemp(prefix='v5-iii-smoke-'))
    try:
        (tmp/'cache').mkdir(parents=True,exist_ok=True)
        (tmp/'z12_scores.csv').write_text('text_id,system,translator\n')
        (tmp/'z12_metadata.json').write_text(json.dumps({'model':MODEL,'revision':REVISION,'license':LICENSE,'device':'cpu'}))
        (tmp/'p2_scores.csv').write_text('text_id,system,translator\n')
        (tmp/'p2_metadata.json').write_text(json.dumps({'model':P2_MODEL,'revision':P2_REVISION,'license':P2_LICENSE,'device':'cpu','machine_label':'Fake'}))
        (tmp/'f1_predictions.json').write_text(json.dumps({'device':'cpu','revision':F1_REVISION,'license':F1_LICENSE,'predictions_machine_probability':{}}))
        iii(device='cpu',out_dir=tmp,smoke=True)
        compare(out_dir=tmp,smoke=True)
        figures(out_dir=tmp,smoke=True)
        ck=checkpoint(out_dir=tmp,smoke=True)
        assert (tmp/'iii_predictions.json').exists()
        assert (tmp/'metrics.csv').exists() and (tmp/'verdicts.json').exists()
        assert len(list((tmp/'figures').glob('*.png')))>=3
        assert (tmp/'qc/checkpoint_v5.md').exists() and ck.get('passed')
        print('SMOKE_OK: iii, compare (fake scores), figures, checkpoint; CPU; temporary output removed')
    finally:shutil.rmtree(tmp,ignore_errors=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['z12','p2','f1','iii','compare','figures','checkpoint'])
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--device', choices=['mps', 'cpu'])
    args = parser.parse_args()
    if args.smoke:
        smoke_downstream();return
    ensure_dirs();device=args.device or select_device()
    if args.stage=='z12':output=z12(device=device)
    elif args.stage=='p2':p2(device=device);output=OUT/'p2_scores.csv'
    elif args.stage=='f1':f1(device=device);output=OUT/'f1_predictions.json'
    elif args.stage=='iii':iii(device=device);output=OUT/'iii_predictions.json'
    elif args.stage=='compare':compare();output=OUT/'SUMMARY.md'
    elif args.stage=='figures':figures();output=OUT/'figures'
    else:checkpoint();output=ROOT/'qc/checkpoint_v5.md'
    print(f'Wrote {output}; device={device}')


if __name__ == '__main__':
    main()
