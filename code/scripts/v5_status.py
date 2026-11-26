#!/usr/bin/env python3
from datetime import datetime,timedelta
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
stage=sys.argv[1];done=int(sys.argv[2]);start=float(sys.argv[3]);device=sys.argv[4]
profile=sys.argv[5] if len(sys.argv)>5 else 'full'
remaining=([8,12,7,3][done:] if profile=='rest2' else [10,75,8,12,7,3][done:])
mins=sum(remaining)
now=datetime.now().astimezone();eta=now+timedelta(minutes=mins)
head=(f'# v5 staged analysis\n- Updated: {now:%Y-%m-%d %H:%M %Z}\n- Stage completed: {stage} ({done}/6); device: {device}.\n'
      f'- Remaining estimate: {mins} min; estimated completion: {eta:%Y-%m-%d %H:%M %Z}.\n\n')
p=root/'STATUS.md';old=p.read_text(encoding='utf-8') if p.exists() else ''
# Replace only the current task header, preserving the historical status below.
cut=old.find('\n## ')
body=old[cut+1:] if cut>=0 else old
p.write_text(head+body,encoding='utf-8')
(root/'logs/status_header.md').write_text(head,encoding='utf-8')
