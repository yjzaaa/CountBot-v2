# Skill Diff & Human-in-the-Loop 设计文档

## 概述

本文档集描述了 CountBot 中 **Skill 文件修改的人工确认** 功能的设计方案。该功能允许在 Skill Markdown 文件被修改前，通过前端界面展示修改对比，并由用户确认、拒绝或编辑后最终生效。

## 设计原则

- **最小侵入**: 不破坏现有代码结构，复用现有组件和样式
- **模块化**: 独立模块，低耦合高内聚
- **实时性**: WebSocket 实时通信，即时响应
- **可靠性**: 异步备份，超时处理，幂等性保证

## 文档列表

| 文档 | 说明 | 关键内容 |
|------|------|----------|
| [skill_diff_frontend.md](./skill_diff_frontend.md) | 前端设计方案 | Vue3 组件设计、组合式函数、样式系统 |
| [human_in_the_loop_backend.md](./human_in_the_loop_backend.md) | 后端设计方案 | Service 架构、备份管理、WebSocket 处理 |
| [websocket_protocol.md](./websocket_protocol.md) | WebSocket 通信协议 | 事件定义、消息格式、状态码 |
| [data_flow.md](./data_flow.md) | 数据流与时序图 | 完整流程图、边界情况、性能考虑 |

## 快速开始

### 1. 理解整体流程

阅读 [data_flow.md](./data_flow.md) 了解完整的系统交互流程。

### 2. 前端开发

参考 [skill_diff_frontend.md](./skill_diff_frontend.md) 实现：
- `SkillDiffModal.vue` - 主弹窗组件
- `DiffViewer.vue` - 差异对比组件
- `DiffEditor.vue` - Markdown 编辑器
- `useSkillDiff.ts` - 组合式函数

### 3. 后端开发

参考 [human_in_the_loop_backend.md](./human_in_the_loop_backend.md) 实现：
- `HumanInTheLoopService` - 核心服务
- `SkillBackupManager` - 备份管理
- `SkillDiffWebSocketHandler` - WebSocket 处理器

### 4. 协议对接

参考 [websocket_protocol.md](./websocket_protocol.md) 实现前后端通信：
- `skill:diff_request` - 后端发起确认请求
- `skill:diff_response` - 前端返回用户决策
- `skill:diff_ack` - 确认收到

## 核心功能点

### 前端

- ✅ 双栏差异对比视图
- ✅ Markdown 语法高亮
- ✅ 编辑模式（实时预览）
- ✅ 确认/拒绝/编辑 三种操作
- ✅ 国际化支持
- ✅ 响应式设计

### 后端

- ✅ WebSocket 实时推送
- ✅ 阻塞式等待用户响应
- ✅ 异步备份原文件（带时间戳）
- ✅ 超时处理（默认 5 分钟）
- ✅ 并发请求管理
- ✅ 幂等性保证

## 文件结构

```
countbot/
├── frontend/src/
│   └── modules/skills/
│       ├── SkillDiffModal.vue
│       ├── components/
│       │   ├── DiffViewer.vue
│       │   ├── DiffEditor.vue
│       │   └── DiffActions.vue
│       └── composables/
│           └── useSkillDiff.ts
├── backend/
│   ├── modules/human_in_the_loop/
│   │   ├── __init__.py
│   │   ├── service.py
│   │   ├── backup.py
│   │   ├── websocket_handler.py
│   │   └── models.py
│   └── logs/
│       └── skills/
│           └── 20260301_143052_data_analysis.md
└── docs/design/
    ├── README.md
    ├── skill_diff_frontend.md
    ├── human_in_the_loop_backend.md
    ├── websocket_protocol.md
    └── data_flow.md
```

## 关键接口

### 前端组合式函数

```typescript
const {
  isVisible,      // 弹窗显示状态
  isEditing,      // 是否编辑模式
  diffData,       // 差异数据
  editedContent,  // 编辑后的内容
  startEdit,      // 开始编辑
  cancelEdit,     // 取消编辑
  handleConfirm,  // 确认
  handleReject    // 拒绝
} = useSkillDiff()
```

### 后端核心方法

```python
# 请求用户确认
final_content = await hitl_service.request_approval(
    skill_name="data_analysis",
    skill_path=Path("skills/data_analysis.md"),
    old_content=original_content,
    new_content=proposed_content,
    author="system"
)

# 处理用户响应
success = await hitl_service.handle_response(response)
```

## 注意事项

1. **大文件处理**: 超过 100KB 的文件建议显示摘要而非完整内容
2. **超时设置**: 默认 5 分钟，可根据需求调整
3. **并发控制**: 建议一次只处理一个 Skill 的修改请求
4. **备份策略**: 备份文件按 `YYYYMMDD_HHMMSS_skillname.md` 格式命名
5. **错误处理**: 所有异常情况需有明确的用户提示

## 后续优化方向

- [ ] 支持批量 Skill 修改确认
- [ ] 添加修改历史记录查询
- [ ] 支持版本对比（与任意历史版本）
- [ ] 添加审批流程（多级确认）
- [ ] 支持评论和讨论

---

**设计**: Kimi
**日期**: 2026-03-01
**版本**: 1.0
