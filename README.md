# Codex Agent Team

让独立开发者只与一个 Codex 项目负责人对话，由它按需组织产品、开发、测试、部署、运维和独立质量评审 Agent，共同完成软件项目。

## 核心范式

```text
用户 -> 项目负责人 -> 目标契约 -> 动态 Agent 团队 -> 独立评审 -> 证据化交付
                                      ^              |
                                      +--- 质量恢复 <-+
```

- **一个入口**：用户不需要管理多个 Agent 对话。
- **动态团队**：角色完整，但只启动任务真正需要的 Agent。
- **任务契约**：每项工作都有范围、依赖、验收标准和证据要求。
- **独立评审**：执行者不能为自己的重要成果做最终放行。
- **质量恢复**：根据可观察信号处理约束遗忘、虚假完成、重复失败和无进展循环。
- **项目记忆**：通过 `.ai-team/` 保存状态，支持中断恢复和需求变更。
- **Git 基线**：代码任务先通过 Git Readiness Gate，并引导用户建立本地版本与远程备份。

## 当前状态

仓库处于 MVP 阶段，已经包含：

- 可校验的 `codex-agent-team` Skill。
- 幂等的项目团队初始化脚本。
- Git/Worktree/远程备份架构、Git Readiness 检测器、任务 Worktree/路径租约管理器与 `.ai-team/git.md` 状态入口。
- 团队角色和任务交接协议。
- 独立评审、质量退化检测和恢复规则。
- PRD、FSD、需求评审结论和快速交付计划。

## 安装

将整个 `codex-agent-team` 目录复制到 Codex 配置的 Skills 目录。例如：

```text
~/.codex/skills/codex-agent-team/
```

安装后在目标项目目录中调用：

```text
$codex-agent-team 帮我创建一个个人项目。我的需求是……
```

Codex 将在目标项目中创建 `.ai-team/` 状态目录。初始化不会默认覆盖已有团队状态。

## 手动验证初始化器

```bash
python codex-agent-team/scripts/init_team.py --path /path/to/project
```

再次运行会保留所有已有状态文件。MVP 初始化器不提供覆盖模式；需要重建状态时应先由用户明确处置现有 `.ai-team/`。

## 文档

- [产品立项简报](docs/00-product-brief.md)
- [需求评审结论](docs/01-requirements-review.md)
- [PRD](docs/02-PRD.md)
- [FSD](docs/03-FSD.md)
- [项目计划](docs/04-project-plan.md)
- [Git 基线变更请求](docs/05-change-request-git-baseline.md)
- [Git 版本控制 ADR](docs/adr/ADR-001-git-version-control.md)

## 重要限制

- 本项目使用 Codex 原生能力，不提供独立 Agent 运行时。
- 实际 Agent 数量、并发、工具和权限取决于当前 Codex 环境。
- 当前项目已初始化本地 Git、建立基线提交并连接 [GitHub 仓库](https://github.com/user9527448/AIDevTeam)；`main` 已完成首次推送和远程提交校验，任务 Worktree 与越界检查已经实现。
- “质量退化”只依据可观察行为判断，不声称检测模型内部智能状态。
- 生产发布、删除、付费和密钥操作仍受 Codex 权限及用户授权约束。

## License

开源许可证将在首次公开发布前确认；当前建议采用 MIT License。
