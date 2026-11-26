import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams['font.family']='DejaVu Serif'
fig,ax=plt.subplots(figsize=(8,4.3),dpi=300); ax.set_xlim(0,100); ax.set_ylim(0,54); ax.axis('off')
INK='#222222'; EDGE='#4a4a4a'
def box(x,y,w,h,title,body,fc,left=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.25,rounding_size=1.2',fc=fc,ec=EDGE,lw=0.8))
    ax.text(x+w/2,y+h-2.6,title,ha='center',va='top',fontsize=7.6,fontweight='bold',color=INK)
    ax.text(x+3 if left else x+w/2,y+h-6.6,body,ha='left' if left else 'center',va='top',fontsize=6.3,color=INK,linespacing=1.35)
def arrow(x1,y1,x2,y2):
    ax.annotate('',xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle='-|>',lw=0.9,color=EDGE,shrinkA=0,shrinkB=0,mutation_scale=8))
C1='#eef3f8'; C2='#f6f1e7'; C3='#eef5ee'
# top row
box(1,30,22,22,'Corpus','Human translations by\nfour translators\n(Zhang et al., Mair,\nMinford, Giles)\n+ machine translations\nof the same stories\n(2 models, 6 strategies,\n3 runs)',C1)
box(26.5,30,20,22,'Preparation','Same steps for human\nand machine texts:\ntitles, notes and closing\ncomments removed\n(Section 4.1)',C1)
box(50,30,22,22,'Detectors (Table 1)','Zero-shot: LogLik,\nLogRank, Fast-DetectGPT,\nBinoculars (LOTO only)\nReleased: OpenAI-RoBERTa\nSupervised: FT-RoBERTa,\nHybrid',C2)
box(75.5,30,23.5,22,'Validation protocols','Same reference\nCross-model\nCross-strategy\nCross-translator\nLOTO, Eqs. (2)–(3)\n(Table 2)',C2)
# bottom row
box(75.5,2,23.5,22,'Leakage audit','Text hash, story and\n512-token chunk overlap\nbetween training and\ntest sets of every fit\n(Section 4.3)',C2)
box(50,2,22,22,'Story-level statistics','10,000 story bootstrap\nsamples: AUROC, AUPRC,\npaired ΔAUROC with\nHolm adjustment\n(Section 3.5)',C3)
box(1,2,45.5,22,'Algorithm 1: reference-aware validation','1  Direction condition (zero-shot scores only)\n2  Reference sensitivity: lower bound of AUROC > 0.5\n    for every held-out translator\n3  Threshold calibration: false alarms on the\n    held-out translator ≤ β\n4  Triage: refer low-scoring texts to human review',C3,left=True)
arrow(23.3,41,26.2,41); arrow(46.8,41,49.7,41); arrow(72.3,41,75.2,41)
arrow(87.25,29.7,87.25,24.3); arrow(75.2,13,72.3,13); arrow(49.7,13,46.8,13)
import os; os.makedirs("papers/paper1/rewrite/figures",exist_ok=True); os.chdir("papers/paper1/rewrite/figures")
fig.savefig("fig1_framework.png",bbox_inches='tight',pad_inches=0.05); fig.savefig('fig1_framework.pdf',bbox_inches='tight',pad_inches=0.05)
