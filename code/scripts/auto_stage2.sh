#!/bin/bash
# 第二阶段无人值守编排（研究者 11-24 授权）：每步检查点；通过 → 下一步；有问题但可继续 → 只重跑问题条目一次 → 重新检查；必须暂停 → 写原因并退出。
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python; R="$PY scripts/stage2_run.py"; LOG=logs/run_log.txt
log(){ echo "$(date -u +%FT%TZ) auto_stage2: $*" >> $LOG; }
hdr(){ echo "$*" > logs/status_header.md; }
pause(){ hdr "## ⚠ 第二阶段已暂停（$(date '+%m-%d %H:%M')），等你处理：$*"; log "PAUSE: $*"; exit 2; }
caf(){ pgrep -f "caffeinate -dimsu" >/dev/null || { nohup caffeinate -dimsu -t 21600 >/dev/null 2>&1 & sleep 1; echo "- $(date -u +%FT%TZ) 防休眠进程已不在运行，自动重启（PID $(pgrep -f 'caffeinate -dimsu' | tr '\n' ' ')）。" >> repro/DEVIATIONS.md; log "caffeinate restarted"; }; }
ckpt(){ # $1 名称；$2 重跑命令
  $PY scripts/checkpoint2.py $1 > logs/checkpoint_$1_console.log 2>&1; c=$?; log "checkpoint $1 rc=$c"
  [ $c -eq 2 ] && pause "检查点 $1：$(grep '必须暂停的原因' qc/checkpoint_$1.md | head -1)"
  if [ $c -eq 1 ]; then echo "- $(date -u +%FT%TZ) 检查点 $1“有问题但可继续”：$(grep '有问题但可继续：' qc/checkpoint_$1.md | head -1)；只重跑问题条目一次后重新检查。" >> repro/DEVIATIONS.md
    eval "$2"; $PY scripts/checkpoint2.py $1 > logs/checkpoint_$1_console.log 2>&1; c=$?; log "re-checkpoint $1 rc=$c"
    [ $c -eq 2 ] && pause "检查点 $1（重跑后）：$(grep '必须暂停的原因' qc/checkpoint_$1.md | head -1)"; fi; }
oa_wait(){ while true; do caf; o=$($R oa-status 2>>logs/stage2/auto_err.log | grep RESULT | awk '{print $2}'); [ "$o" = "idle" ] && break; sleep 300; done; }
spar_loop(){ while true; do caf; o=$($R oa-submit spar 2>>logs/stage2/auto_err.log | tee -a logs/stage2/spar_loop.log | grep RESULT | awk '{print $2}')
  case "$o" in none) break;; budget) echo budget > logs/stage2/spar_loop.flag; break;; submitted) oa_wait;; *) sleep 120;; esac; done; }
mkdir -p logs/stage2; log "start"
hdr "## 第二阶段进行中（$(date '+%m-%d %H:%M') 起）：DeepSeek 校准 → 全量 → 检查点 → OpenAI。"
# ---- DeepSeek ----
$R calibrate deepseek > logs/stage2/ds_calibrate.log 2>&1; $R calreport > /dev/null 2>&1; log "deepseek calibrated"
$R full deepseek > logs/stage2/ds_full.log 2>&1; log "deepseek full done"
ckpt deepseek_full2 "$R calibrate deepseek >> logs/stage2/ds_calibrate.log 2>&1; $R full deepseek >> logs/stage2/ds_full.log 2>&1"
# ---- OpenAI round A ----
o=$($R oa-submit A 2>>logs/stage2/auto_err.log | tee logs/stage2/oa_A_submit.log | grep RESULT | awk '{print $2}')
[ "$o" = "budget" ] && pause "OpenAI 第 A 批：已花费 + 预估超过 \$45，未提交（$(sed -n 2p logs/stage2/oa_A_submit.log)）"
[ "$o" = "submitted" ] || pause "OpenAI 第 A 批提交异常：$(tail -2 logs/stage2/oa_A_submit.log | tr '\n' ' ')"
oa_wait; $R calreport > /dev/null 2>&1
ckpt openai_roundA "$R oa-submit A >> logs/stage2/oa_A_submit.log 2>&1; oa_wait"
# ---- S5（普通调用）与 SPAR 后续轮次（Batch）并行 ----
$R oa-s5est > logs/stage2/oa_s5est.log 2>&1 || pause "OpenAI S5 后续轮次：$(tail -1 logs/stage2/oa_s5est.log)，超过 \$45 上限，未开始"
( $R oa-s5sync > logs/stage2/oa_s5sync.log 2>&1; log "openai S5 sync done" ) &
S5PID=$!
spar_loop; log "openai SPAR batch loop done"
wait $S5PID
[ -f logs/stage2/spar_loop.flag ] && pause "OpenAI SPAR 后续轮次：已花费 + 预估超过 \$45，未提交"
$R calreport > /dev/null 2>&1
# ---- 总检查 ----
ckpt final2 "$R full deepseek >> logs/stage2/ds_full.log 2>&1; $R oa-s5sync >> logs/stage2/oa_s5sync.log 2>&1; spar_loop"
$PY scripts/finalize_stage2.py > logs/stage2/finalize.log 2>&1 || pause "冻结 outputs_v2.0 失败：$(tail -1 logs/stage2/finalize.log)"
log "finalized: $(head -1 logs/stage2/finalize.log)"
echo "| $(date '+%m-%d %H:%M') | 第二阶段完成：总检查通过，$(head -1 logs/stage2/finalize.log)。不自动开始评估或交叉评审，等研究者确认 | 授权流程 | 用户（预先授权） |" >> repro/LAB_NOTEBOOK.md
$PY scripts/stage2_summary.py > /dev/null 2>&1
tar --exclude='./raw' --exclude='./.venv' --exclude='./backups' --exclude='./.git' -czf "backups/spar聊斋_$(date +%Y%m%d_%H%M)_stage2_final.tar.gz" .
git add -A && git -c user.name=Lelezhao -c user.email=355891474+lelezhao956-wq@users.noreply.github.com commit -q -m "Stage 2 complete: final checkpoint, outputs_v2.0 frozen with MANIFEST, backup

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
log "stage 2 done; stopping caffeinate"; pkill -f "caffeinate -dimsu"; exit 0
