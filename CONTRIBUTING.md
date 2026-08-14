# 为 Codex Agent Team 贡献

感谢你帮助改进这一套面向独立开发者的 AI Agent 团队范式。贡献应优先提升可复用性、安全性、证据质量或首次使用体验。

## 开始开发

1. Fork 并克隆仓库。
2. 从最新 `main` 创建主题分支。
3. 使用 Python 3.10+ 和 Git；当前自动化脚本仅依赖 Python 标准库。
4. 修改 Skill 时同步检查 `SKILL.md`、相关 `references/`、脚本和测试是否一致。

运行完整测试：

```bash
python -m unittest discover -s tests -v
```

如果本机安装了 Codex 的 `skill-creator`，同时运行其 `quick_validate.py` 校验 `codex-agent-team` 目录。

## 提交要求

- 一个 Pull Request 聚焦一个问题或目标。
- 为行为变更添加或更新自动化测试。
- 不提交令牌、密码、私钥、真实用户数据或带凭据的远程 URL。
- 保留现有安全边界：外部写入需授权，不默认强推，不改写用户历史，不让产出者批准自己的重要成果。
- 在 Pull Request 中列出变更文件、实际执行的检查、结果和残余风险。

建议提交信息：

```text
feat: add a user-visible capability
fix: correct unsafe or incorrect behavior
docs: clarify usage or constraints
test: improve verification coverage
```

## 报告问题

请使用仓库的 Issue 模板，并提供最小复现步骤、Codex/操作系统/Git/Python 环境、预期行为、实际行为和已去除敏感信息的日志。安全问题请遵循 [安全策略](SECURITY.md)，不要在公开 Issue 中粘贴凭据或可利用细节。

## 评审标准

维护者会检查需求匹配、正确性、完整性、范围纪律、一致性和可维护性。涉及 Skill 协议或安全边界的重要变更在合并前需要独立评审证据。
