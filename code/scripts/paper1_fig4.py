import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon
plt.rcParams['font.family']='DejaVu Serif'
fig,ax=plt.subplots(figsize=(8,5.6),dpi=300); ax.set_xlim(0,100); ax.set_ylim(-9,70); ax.axis('off')
EDGE='#4a4a4a'; INK='#222222'; C1='#eef3f8'; C2='#f6f1e7'; C3='#eef5ee'; CR='#f7eaea'
def box(cx,cy,w,h,text,fc,bold=False,fs=6.6):
    ax.add_patch(FancyBboxPatch((cx-w/2,cy-h/2),w,h,boxstyle='round,pad=0.25,rounding_size=1.0',fc=fc,ec=EDGE,lw=0.8))
    ax.text(cx,cy,text,ha='center',va='center',fontsize=fs,color=INK,fontweight='bold' if bold else 'normal',linespacing=1.3)
def diamond(cx,cy,w,h,text,fc=C2):
    ax.add_patch(Polygon([(cx,cy+h/2),(cx+w/2,cy),(cx,cy-h/2),(cx-w/2,cy)],closed=True,fc=fc,ec=EDGE,lw=0.8))
    ax.text(cx,cy,text,ha='center',va='center',fontsize=6.3,color=INK,linespacing=1.25)
def arrow(x1,y1,x2,y2,label=None,lx=0,ly=0):
    ax.annotate('',xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle='-|>',lw=0.9,color=EDGE,mutation_scale=8,shrinkA=0,shrinkB=0))
    if label: ax.text((x1+x2)/2+lx,(y1+y2)/2+ly,label,fontsize=6.2,color=INK,ha='center',va='center',style='italic')
X=36
box(X,65,46,7,'Collect human translations by three or more translators\nand machine translations of the same source texts',C1)
diamond(X,52.5,40,11,'Step 1 (zero-shot scores)\nDirection consistent across\ntraining translators?')
diamond(X,37.5,40,11,'Step 2\nAUROC lower bound > 0.5 for\nevery held-out translator?')
diamond(X,22.5,40,11,'Step 3\nFalse alarms on an unseen\ntranslator within tolerance β?')
box(84,45,26,9,'Reject the detector\nfor this material',CR,bold=True)
box(X-19,8,30,8.5,'Triage with threshold τ:\nrefer texts with f(x) < τ',C3)
box(X+19,8,30,8.5,'Ranking only: order submissions\nso that the lowest scores\nare read first',C3)
box(X,-4.5,52,6.5,'Human review against the source and published translations;\na score is never treated as proof',C1)
arrow(X,61.5,X,58)
arrow(X,47,X,43,'yes',lx=2.5)
arrow(X,32,X,28,'yes',lx=2.5)
arrow(X+20,52.5,71,47.5,'no',ly=1.8)
arrow(X+20,37.5,71,42.5,'no',ly=-1.8)
arrow(X-7,17.6,X-19,12.3,'yes',lx=-2.5)
arrow(X+7,17.6,X+19,12.3,'no',lx=2.5)
arrow(X-19,3.7,X-12,-1.2); arrow(X+19,3.7,X+12,-1.2)
import os; os.makedirs("papers/paper1/rewrite/figures",exist_ok=True); os.chdir("papers/paper1/rewrite/figures")
fig.savefig("fig4_screening_workflow.png",bbox_inches='tight',pad_inches=0.05); fig.savefig('fig4_screening_workflow.pdf',bbox_inches='tight',pad_inches=0.05)
