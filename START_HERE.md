# 啟動方式 / Launch instructions

1. 建立一個新 GitHub repository（建議暫時使用 private，名稱可暫定 `ci-failure-digest`；尚未查重）。
2. 把本任務包內的檔案與目錄放進 repository 根目錄，包含隱藏的 `.github` 資料夾。
3. Commit / push 任務資料。使用 GitHub Copilot cloud agent 可建立 issue 並指派 Copilot（功能視方案及 repository 設定而定）；或在 VS Code 開啟此資料夾，使用 Copilot 的 Agent 模式。
4. 將下列英文指令貼給 Copilot，讓它自主完成。保留原始任務 commit，方便比較完成結果。

## Copilot prompt / Issue body

Read AGENTS.md, .github/copilot-instructions.md, docs/SPEC.md and docs/ACCEPTANCE.md in full. Implement the complete CI Failure Digest MVP from scratch in this repository. Follow every phase in AGENTS.md, add the required tests and CI, run the actual verification commands, and produce docs/IMPLEMENTATION_REPORT.md with evidence. Do not stop after planning or leave TODO-only implementations. Do not modify the golden fixtures or relax acceptance criteria. Keep all work within the MVP scope. Do not merge or publish releases. If blocked, complete all independent work and report the exact blocker. Deliver the working implementation and a factual summary of test results.

## 審查方式

完成後在本機執行（先確認已安裝 Python 3.10+）：

```sh
python -m unittest discover -s tests -v
python digest.py examples/failed.log --format json
python digest.py examples/failed.log --format markdown
```

核對 `examples/expected.json`，檢查 `docs/IMPLEMENTATION_REPORT.md`，以及 GitHub Actions 實際結果。CI 設定存在不代表 CI 已通過。不要只看代理自稱完成的摘要。
