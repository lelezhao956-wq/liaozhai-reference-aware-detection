"""提交前费用估算（tiktoken o200k_base 计输入；输出按每汉字 token 系数估算）。结果追加到 logs/estimates.csv。
用法: python scripts/estimate.py trial|full [out_per_hanzi] [review_out_tokens]
未生成的前置输出（初译、意见）按同样系数估算长度后计入后续步骤的输入。
"""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C, tiktoken
cfg = C.load_cfg(); enc = tiktoken.get_encoding('o200k_base'); tok = lambda s: len(enc.encode(s))
scope = sys.argv[1]; k = float(sys.argv[2]) if len(sys.argv) > 2 else 1.9; rv = int(sys.argv[3]) if len(sys.argv) > 3 else 330
stories = cfg['trial_stories'] if scope == 'trial' else [s['id'] for s in cfg['stories']]
runs = 1 if scope == 'trial' else len(cfg['runs'])
n = inp = out = 0
for st in stories:
    paras, _ = C.source_paras(cfg, st); h = C.hanzi(paras)
    fake_tr = 'word ' * int(h * k * 0.75)               # 约 h*k token 的英文占位
    fake_rv = 'word ' * int(rv * 0.75)
    prev = {'S1_translate': fake_tr, 'S2_selfreview': fake_rv, 'S3_cultural': fake_rv, 'S3_style': fake_rv}
    for sysn, steps in cfg['systems'].items():
        for step in steps:
            msgs, _ = C.build_messages(step, paras, prev)
            n += runs; inp += runs * sum(tok(m['content']) + 4 for m in msgs)
            out += runs * (rv if step in cfg['review_steps'] else int(h * k))
P = cfg['prices_usd_per_1M']
rows = [('openai_standard', P['openai_standard']), ('openai_batch', P['openai_batch']),
        ('deepseek_offpeak', P['deepseek_offpeak']), ('deepseek_peak', P['deepseek_peak'])]
f = C.ROOT / 'logs' / 'estimates.csv'; new = not f.exists()
with open(f, 'a', newline='', encoding='utf-8') as o:
    w = csv.writer(o)
    if new: w.writerow(['time_utc', 'scope', 'price_tier', 'requests', 'est_input_tokens', 'est_output_tokens', 'est_cost_no_cache', 'out_per_hanzi', 'review_out', 'config_sha256'])
    for name, p in rows:
        c = (inp * p['input'] + out * p['output']) / 1e6
        w.writerow([C.iso(C.utcnow()), scope, name, n, inp, out, round(c, 4), k, rv, cfg['_sha256']])
        print(f'{scope} {name}: {n} 请求, 输入≈{inp:,} 输出≈{out:,} token, 不计缓存≈${c:.2f}（单个模型）')
