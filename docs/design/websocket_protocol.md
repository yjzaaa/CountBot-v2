# Human-in-the-Loop WebSocket 协议规范

## 1. 概述

本文档定义了 Human-in-the-Loop 功能中前端与后端之间的 WebSocket 通信协议。

### 1.1 连接
- **端点**: `/ws/skill-diff`
- **协议**: WebSocket (ws/wss)
- **认证**: 复用现有 WebSocket 认证机制

### 1.2 消息格式
所有消息均为 JSON 格式，包含以下字段：
```json
{
  "event": "string",      // 事件类型
  "data": {},             // 事件数据（可选）
  "timestamp": 1234567890 // 时间戳（可选）
}
```

## 2. 事件定义

### 2.1 后端 → 前端

#### skill:diff_request
当 Skill 文件需要修改时，后端发送此事件请求用户确认。

```json
{
  "event": "skill:diff_request",
  "data": {
    "requestId": "uuid-string",
    "skillName": "data_analysis",
    "skillPath": "/path/to/skill.md",
    "oldContent": "# Original content...",
    "newContent": "# Modified content...",
    "timestamp": 1709234567.89,
    "author": "system"
  }
}
```

**字段说明：**
| 字段 | 类型 | 说明 |
|------|------|------|
| requestId | string | 唯一请求 ID |
| skillName | string | 技能名称 |
| skillPath | string | 技能文件路径 |
| oldContent | string | 原文件内容 |
| newContent | string | 新文件内容 |
| timestamp | number | Unix 时间戳（秒） |
| author | string | 修改发起者 |

---

#### skill:diff_ack
后端确认收到前端响应。

```json
{
  "event": "skill:diff_ack",
  "data": {
    "requestId": "uuid-string",
    "success": true
  }
}
```

---

#### skill:diff_cancel_ack
后端确认取消请求。

```json
{
  "event": "skill:diff_cancel_ack",
  "data": {
    "requestId": "uuid-string",
    "success": true
  }
}
```

---

#### skill:diff_timeout
当请求超时时，后端发送此事件通知前端。

```json
{
  "event": "skill:diff_timeout",
  "data": {
    "requestId": "uuid-string",
    "skillName": "data_analysis",
    "message": "Request timeout after 300s"
  }
}
```

---

### 2.2 前端 → 后端

#### skill:diff_response
用户确认或编辑后，前端发送此事件。

**确认（无编辑）：**
```json
{
  "event": "skill:diff_response",
  "data": {
    "requestId": "uuid-string",
    "approved": true,
    "content": "# Modified content..."
  }
}
```

**确认（有编辑）：**
```json
{
  "event": "skill:diff_response",
  "data": {
    "requestId": "uuid-string",
    "approved": true,
    "content": "# User edited content..."
  }
}
```

**拒绝：**
```json
{
  "event": "skill:diff_response",
  "data": {
    "requestId": "uuid-string",
    "approved": false,
    "rejected": true
  }
}
```

**字段说明：**
| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| requestId | string | 是 | 对应请求的 ID |
| approved | boolean | 是 | 是否批准 |
| content | string | 否 | 编辑后的内容（批准时） |
| rejected | boolean | 否 | 是否明确拒绝 |

---

#### skill:diff_cancel
用户主动取消等待中的请求（可选）。

```json
{
  "event": "skill:diff_cancel",
  "data": {
    "requestId": "uuid-string"
  }
}
```

---

#### skill:diff_ping
心跳包（可选，用于保持连接）。

```json
{
  "event": "skill:diff_ping",
  "data": {
    "requestId": "uuid-string"
  }
}
```

---

## 3. 状态码

### 3.1 错误事件

```json
{
  "event": "error",
  "data": {
    "code": "INVALID_REQUEST",
    "message": "Request ID not found",
    "requestId": "uuid-string"
  }
}
```

**错误码列表：**
| 错误码 | 说明 |
|--------|------|
| INVALID_REQUEST | 请求格式无效 |
| REQUEST_NOT_FOUND | 请求 ID 不存在或已过期 |
| REQUEST_ALREADY_PROCESSED | 请求已被处理 |
| UNAUTHORIZED | 未授权 |
| INTERNAL_ERROR | 内部错误 |

---

## 4. 通信流程

### 4.1 正常流程（确认）

```
后端                              前端
 |                                 |
 |---- skill:diff_request ------->|  弹出 Diff 弹窗
 |                                 |
 |<--- skill:diff_response -------|  用户点击"确认"
 |                                 |
 |---- skill:diff_ack ----------->|  确认收到
 |                                 |
 [写入文件]                        |
 |                                 |
```

### 4.2 编辑流程

```
后端                              前端
 |                                 |
 |---- skill:diff_request ------->|  弹出 Diff 弹窗
 |                                 |
 |                                 |  用户点击"编辑"
 |                                 |  进入编辑模式
 |                                 |
 |<--- skill:diff_response -------|  用户编辑后"保存并确认"
 |     (包含编辑后的 content)      |
 |                                 |
 |---- skill:diff_ack ----------->|  确认收到
 |                                 |
 [写入编辑后的内容]                 |
 |                                 |
```

### 4.3 拒绝流程

```
后端                              前端
 |                                 |
 |---- skill:diff_request ------->|  弹出 Diff 弹窗
 |                                 |
 |<--- skill:diff_response -------|  用户点击"拒绝"
 |     (rejected: true)            |
 |                                 |
 |---- skill:diff_ack ----------->|  确认收到
 |                                 |
 [取消写入操作]                     |
 |                                 |
```

### 4.4 超时流程

```
后端                              前端
 |                                 |
 |---- skill:diff_request ------->|  弹出 Diff 弹窗
 |                                 |
 |                                 |  用户无响应...
 |                                 |
 |---- skill:diff_timeout -------->|  超时通知
 |                                 |
 [取消写入操作]                     |
 |                                 |
```

---

## 5. 实现参考

### 5.1 前端实现

```typescript
// composables/useSkillDiffWebSocket.ts
export function useSkillDiffWebSocket() {
  const ws = useWebSocket('/ws/skill-diff')
  
  const sendResponse = (response: SkillDiffResponse) => {
    ws.send({
      event: 'skill:diff_response',
      data: response
    })
  }
  
  const sendCancel = (requestId: string) => {
    ws.send({
      event: 'skill:diff_cancel',
      data: { requestId }
    })
  }
  
  return {
    sendResponse,
    sendCancel
  }
}
```

### 5.2 后端实现

```python
# api/ws/skill_diff.py
from fastapi import APIRouter, WebSocket

router = APIRouter()

@router.websocket("/ws/skill-diff")
async def skill_diff_websocket(websocket: WebSocket):
    handler = SkillDiffWebSocketHandler(hitl_service)
    await handler.handle(websocket)
```

---

## 6. 安全考虑

1. **认证**: WebSocket 连接必须经过身份验证
2. **限流**: 限制每个用户的并发请求数
3. **内容验证**: 前端提交的内容需在后端再次验证
4. **超时**: 设置合理的超时时间防止资源占用

---

**作者**: Kimi
**日期**: 2026-03-01
**版本**: 1.0
