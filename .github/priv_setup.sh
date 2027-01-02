#!/usr/bin/env bash
# 私人資料工作區：工作目錄變成私人資料倉庫（newstar721021-spec/srar-data）的 git，
# 再把公開程式碼（_code）和私人演算法（algo/）放進來。之後的 git add/commit/pull/push 都對私人倉庫。
# 不印金鑰、不印演算法內容。
set -euo pipefail
T="$(printf '%s' "${DATA_T:-}" | tr -d '[:space:]')"
[ -n "$T" ] || { echo "沒有 DATA_TOKEN"; exit 1; }
echo "::add-mask::$T"
git init -q -b main .
git remote add origin "https://x-access-token:${T}@github.com/newstar721021-spec/srar-data.git"
git config core.sparseCheckout true
{ printf '%s\n' "${SPARSE:-/*}"; echo "/algo/"; echo "/.gitignore"; } | sed '/^\s*$/d' > .git/info/sparse-checkout
ok=0; for i in 1 2 3; do git fetch -q --depth 1 origin main && { ok=1; break; }; sleep 10; done
[ $ok = 1 ] || { echo "私人倉庫抓不到"; exit 1; }
git checkout -q -B main origin/main
git branch -q -u origin/main main
(cd _code && tar --exclude=./.git --exclude=./.gitignore -cf - .) | tar -xf -
[ -d algo ] && cp algo/*.py . 2>/dev/null || true
echo "私人工作區好了：資料 $(find data -type f 2>/dev/null | wc -l) 個檔"
