"""参考型 COMET 打分（在 .venv_comet 中运行）：读 results/cache/comet_segments.jsonl，写 comet_ref_scores.csv。模型版本固定。"""
import csv, json, sys, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent; CACHE = R / 'results' / 'cache'
import os
from huggingface_hub import snapshot_download
from comet import load_from_checkpoint
WHICH = sys.argv[1] if len(sys.argv) > 1 else 'ref'          # ref = wmt22-comet-da；kiwi = wmt22-cometkiwi-da
REPO = {'ref': ('Unbabel/wmt22-comet-da', '2760a223ac957f30acfb18c8aa649b01cf1d75f2'), 'kiwi': ('Unbabel/wmt22-cometkiwi-da', '1ad785194e391eebc6c53e2d0776cada8f83179a')}[WHICH]
tok = None
if WHICH == 'kiwi':                                            # token 只在进程内读取，不打印
    tok = [l.split('=', 1)[1].strip() for l in open(os.path.expanduser(os.environ.get('LIAOZHAI_ENV', 'liaozhai_study/.env'))) if l.startswith('HF_TOKEN=')][0]
p = snapshot_download(REPO[0], revision=REPO[1], token=tok)
model = load_from_checkpoint(str(Path(p) / 'checkpoints' / 'model.ckpt'))
segs = [json.loads(l) for l in open(CACHE / ('comet_subsegments.jsonl' if WHICH == 'ref' else 'kiwi_subsegments.jsonl'), encoding='utf-8')]   # 已按补充 3 切分的子片段
out = CACHE / ('comet_ref_scores.csv' if WHICH == 'ref' else 'kiwi_scores.csv'); done = {}
if out.exists(): done = {r['id']: r['score'] for r in csv.DictReader(open(out, encoding='utf-8'))}
todo = [s for s in segs if s['id'] not in done]; print('segments', len(segs), 'todo', len(todo), flush=True)
t0 = time.time()
for i in range(0, len(todo), 512):
    chunk = todo[i:i + 512]
    data = [({'src': s['src'], 'mt': s['mt'], 'ref': s['ref']} if WHICH == 'ref' else {'src': s['src'], 'mt': s['mt']}) for s in chunk]
    try: pr = model.predict(data, batch_size=16, gpus=1, accelerator='mps', progress_bar=False)
    except Exception as e:
        print('mps failed, cpu:', type(e).__name__, flush=True); pr = model.predict(data, batch_size=16, gpus=0, progress_bar=False)
    for s, sc in zip(chunk, pr.scores): done[s['id']] = sc
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['id', 'score']); w.writerows(done.items())
    print(f'{min(i + 512, len(todo))}/{len(todo)} ({time.time() - t0:.0f}s)', flush=True)
print('model', f'{REPO[0]}@{REPO[1][:8]}', 'done')
