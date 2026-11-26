#!/bin/bash
# 等第一遍（1200 上限）结束 → 第二遍断点续跑（2000 上限，只重做截断评审及下游）→ DeepSeek 检查点（本地）
cd "$(dirname "$0")/.." || exit 1
while ps -axo command | grep -v grep | grep -q "scripts/run_sync.py full deepseek"; do sleep 20; done
echo "$(date -u +%FT%TZ) pass1 ended; starting pass2 (review cap 2000)" >> logs/run_log.txt
.venv/bin/python -u scripts/run_sync.py full deepseek > logs/deepseek_full_console3.log 2>&1
echo "$(date -u +%FT%TZ) pass2 ended rc=$?; running checkpoint deepseek_full" >> logs/run_log.txt
.venv/bin/python scripts/checkpoint.py deepseek_full > logs/checkpoint_deepseek_full_console.log 2>&1
echo "$(date -u +%FT%TZ) checkpoint deepseek_full rc=$?" >> logs/run_log.txt
