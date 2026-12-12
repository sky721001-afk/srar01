name: 匯入CB歷史
on:
  push:
    paths:
      - "import/cb/**"
  workflow_dispatch:
permissions:
  contents: write
concurrency:
  group: data-write
  cancel-in-progress: false
jobs:
  cbimport:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -r requirements.txt
      - name: 匯入 CB 歷史
        run: python -u cb_import.py
      - name: 列出還沒上傳歷史的 CB
        if: always()
        run: python -u cb_status.py
      - name: 存回 GitHub
        if: always()
        run: |
          git config user.name "bot"
          git config user.email "bot@users.noreply.github.com"
          git add -A data import
          git diff --cached --quiet || (git commit -m "import cb history" && git pull --rebase && git push)
