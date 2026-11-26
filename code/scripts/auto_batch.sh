#!/bin/bash
# OpenAI Batch 无人值守循环（用户 11-24 授权）：每 10 分钟 status；某轮取回后 → 本地检查点：
#   通过 → 提交下一轮；有问题但可继续 → 只重发问题条目（每条最多一次）→ 取回后重新检查；必须暂停 → 写原因到 STATUS 开头并退出。
# 第 3 轮通过后：final 总检查 → 冻结 outputs_v1.0 → git → 备份 → 关闭本流程启动的 caffeinate。
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python; LOG=logs/run_log.txt; D=logs/openai_batch
log(){ echo "$(date -u +%FT%TZ) auto_batch: $*" >> $LOG; }
hdr(){ $PY scripts/status_header.py >/dev/null 2>&1; $PY scripts/openai_batch.py status > $D/last_status.txt 2>&1; }
pause(){ echo "$*" > logs/pause_reason.txt; log "PAUSE: $*"; hdr; exit 2; }
caf(){ if ! pgrep -f "caffeinate -dimsu" >/dev/null; then nohup caffeinate -dimsu -t 43200 >/dev/null 2>&1 & sleep 1
       P=$(pgrep -f "caffeinate -dimsu" | tr '\n' ' ')
       echo "- $(date -u +%FT%TZ) 防休眠进程已不在运行（到期或意外退出），自动重启，新 PID ${P}。" >> repro/DEVIATIONS.md; log "caffeinate restarted $P"; fi; }
gitc(){ git add -A && git -c user.name=Lelezhao -c user.email=355891474+lelezhao956-wq@users.noreply.github.com commit -q -m "$1

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"; }
round_of(){ $PY -c "import json;s=json.load(open('$D/state.json'));b=s['batches'];print(len(b), 'busy' if any(x['status']!='collected' for x in b) else 'idle', b[-1].get('kind','round') if b else 'none')"; }
log "start"
while true; do
  caf
  $PY scripts/status_header.py >/dev/null 2>&1
  $PY scripts/openai_batch.py status > $D/last_status.txt 2>&1 || { log "status error"; sleep 600; continue; }
  read N S K <<< "$(round_of)"
  if [ "$S" = "idle" ]; then
    # 第几轮“步骤”：按已完成的 S1/评审/修改判断（重发批次不改变轮次）
    STEP=$($PY - <<'PY'
import json,sys; sys.path.insert(0,'scripts'); import openai_batch as B
st=B.load_state(); p=B.pending(st)
steps={r[1]['step'] for r in p if r[1]['attempt'] == 0}   # 重发条目不决定轮次
print(1 if 'S1_translate' in steps else 2 if steps & {'S2_selfreview','S3_cultural','S3_style'} else 3 if steps else 0)
PY
)
    DONE_ROUND=$(( STEP==0 ? 3 : STEP-1 ))
    if [ "$DONE_ROUND" -ge 1 ]; then
      $PY scripts/checkpoint.py openai_round${DONE_ROUND} > logs/checkpoint_openai_round${DONE_ROUND}_console.log 2>&1; crc=$?
      log "checkpoint openai_round${DONE_ROUND} rc=${crc}"
      if [ $crc -eq 2 ]; then pause "OpenAI 第 ${DONE_ROUND} 轮检查点：必须暂停（$(grep '必须暂停的原因' qc/checkpoint_openai_round${DONE_ROUND}.md | head -1)）"; fi
      if [ $crc -eq 1 ]; then
        $PY scripts/openai_batch.py reruns > $D/last_submit.txt 2>&1
        if grep -q "已提交" $D/last_submit.txt; then
          echo "- $(date -u +%FT%TZ) OpenAI 第 ${DONE_ROUND} 轮检查点“有问题但可继续”：只重发问题条目（每条最多一次），取回后重新检查。$(head -1 $D/last_submit.txt)" >> repro/DEVIATIONS.md
          log "reruns submitted"; sleep 600; continue
        fi
        log "no reruns possible; continuing"
      fi
    fi
    if [ "$STEP" -eq 0 ]; then
      $PY scripts/checkpoint.py final > logs/checkpoint_final_console.log 2>&1; frc=$?; log "final checkpoint rc=${frc}"
      [ $frc -eq 2 ] && pause "总检查：必须暂停（$(grep '必须暂停的原因' qc/checkpoint_final.md | head -1)）"
      $PY scripts/finalize_stage1.py > logs/finalize_console.txt 2>&1 || pause "冻结 outputs_v1.0 失败：$(tail -1 logs/finalize_console.txt)"
      log "finalized: $(tail -1 logs/finalize_console.txt)"
      echo "| $(date '+%m-%d %H:%M') | 第一阶段完成：总检查（rc=${frc}），译文冻结到 outputs_v1.0/（$(tail -1 logs/finalize_console.txt)）。不自动开始 S4、S5、SPAR，等研究者确认 | 用户授权流程 | 用户（预先授权） |" >> repro/LAB_NOTEBOOK.md
      tar --exclude='./raw' --exclude='./.venv' --exclude='./backups' --exclude='./.git' -czf "backups/spar聊斋_$(date +%Y%m%d_%H%M)_stage1_final.tar.gz" .
      hdr; gitc "Stage 1 complete: final checkpoint, outputs_v1.0 frozen with MANIFEST, backup"
      log "stage 1 done; stopping caffeinate"; pkill -f "caffeinate -dimsu"
      hdr; exit 0
    fi
    $PY scripts/openai_batch.py submit > $D/last_submit.txt 2>&1
    if grep -q "已提交" $D/last_submit.txt; then log "submitted round for step ${STEP}: $(tail -1 $D/last_submit.txt)"; echo "| $(date '+%m-%d %H:%M') | 提交 OpenAI Batch 第 ${STEP} 轮（$(head -1 $D/last_submit.txt)） | 上一轮检查点未判为暂停 | 用户（预先授权） |" >> repro/LAB_NOTEBOOK.md; gitc "OpenAI Batch round ${STEP} submitted"
    elif grep -q "超过上限" $D/last_submit.txt; then pause "费用：已花费 + 第 ${STEP} 轮预估超过上限，未提交（$(sed -n 2p $D/last_submit.txt)）"
    else pause "提交异常：$(tail -2 $D/last_submit.txt | tr '\n' ' ')"; fi
  fi
  hdr
  sleep 600
done
