# Human-in-the-Loop 后端设计方案

## 1. 概述

### 1.1 功能描述
`Human-in-the-Loop` 功能允许在 Skill Markdown 文件被修改前，通过 WebSocket 通知前端用户进行人工审核。用户可以选择确认、拒绝或编辑修改内容。

### 1.2 核心特性
- **异步备份**: 修改前自动备份原文件到 `logs/skills/`
- **实时通知**: WebSocket 推送待审核请求
- **阻塞式确认**: 后端等待用户响应后才执行写入
- **幂等性**: 相同的 requestId 只处理一次

## 2. 架构设计

```
backend/
├── modules/
│   └── human_in_the_loop/
│       ├── __init__.py
│       ├── service.py          # 核心服务
│       ├── backup.py           # 备份管理
│       ├── websocket_handler.py # WebSocket 处理器
│       └── models.py           # 数据模型
├── api/
│   └── ws/
│       └── skill_diff.py       # WebSocket 路由
└── logs/
    └── skills/                 # Skill 备份目录
        └── {timestamp}_{skill_name}.md
```

## 3. 数据模型

### 3.1 models.py

```python
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


class DiffStatus(Enum):
    PENDING = "pending"      # 等待用户确认
    APPROVED = "approved"    # 用户已确认
    REJECTED = "rejected"    # 用户已拒绝
    EXPIRED = "expired"      # 超时过期
    CANCELLED = "cancelled"  # 被取消


@dataclass
class SkillDiffRequest:
    """Skill 修改请求"""
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    skill_name: str
    skill_path: str
    old_content: str
    new_content: str
    timestamp: datetime = field(default_factory=datetime.now)
    author: str = "system"
    status: DiffStatus = DiffStatus.PENDING
    response_content: Optional[str] = None  # 用户编辑后的内容
    
    def to_dict(self) -> dict:
        return {
            "requestId": self.request_id,
            "skillName": self.skill_name,
            "skillPath": self.skill_path,
            "oldContent": self.old_content,
            "newContent": self.new_content,
            "timestamp": self.timestamp.timestamp(),
            "author": self.author,
        }


@dataclass
class SkillDiffResponse:
    """Skill 修改响应"""
    request_id: str
    approved: bool
    content: Optional[str] = None  # 编辑后的内容
    rejected: bool = False
    
    @classmethod
    def from_dict(cls, data: dict) -> "SkillDiffResponse":
        return cls(
            request_id=data["requestId"],
            approved=data["approved"],
            content=data.get("content"),
            rejected=data.get("rejected", False)
        )
```

## 4. 核心服务

### 4.1 service.py

```python
import asyncio
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Dict, Optional

from loguru import logger

from .models import SkillDiffRequest, SkillDiffResponse, DiffStatus
from .backup import SkillBackupManager


class HumanInTheLoopService:
    """
    Human-in-the-Loop 核心服务
    
    管理 Skill 修改请求的整个生命周期：
    1. 创建请求并发送给前端
    2. 等待用户响应（阻塞）
    3. 处理用户响应
    4. 执行最终写入
    """
    
    def __init__(
        self,
        websocket_manager,
        backup_dir: Path,
        timeout: float = 300.0,  # 5分钟超时
    ):
        self.ws_manager = websocket_manager
        self.backup_manager = SkillBackupManager(backup_dir)
        self.timeout = timeout
        
        # 存储待处理的请求
        self._pending_requests: Dict[str, SkillDiffRequest] = {}
        self._response_events: Dict[str, asyncio.Event] = {}
        self._responses: Dict[str, SkillDiffResponse] = {}
        
        logger.info(f"HumanInTheLoopService initialized, backup_dir={backup_dir}")
    
    async def request_approval(
        self,
        skill_name: str,
        skill_path: Path,
        old_content: str,
        new_content: str,
        author: str = "system"
    ) -> Optional[str]:
        """
        请求用户确认修改
        
        Args:
            skill_name: 技能名称
            skill_path: Skill 文件路径
            old_content: 原文件内容
            new_content: 新文件内容
            author: 修改作者
            
        Returns:
            用户确认/编辑后的内容，如果拒绝则返回 None
            
        Raises:
            TimeoutError: 用户响应超时
        """
        # 创建请求
        request = SkillDiffRequest(
            skill_name=skill_name,
            skill_path=str(skill_path),
            old_content=old_content,
            new_content=new_content,
            author=author
        )
        
        # 存储请求
        self._pending_requests[request.request_id] = request
        self._response_events[request.request_id] = asyncio.Event()
        
        try:
            # 发送 WebSocket 通知
            await self._send_diff_request(request)
            
            logger.info(
                f"Skill diff request sent: {request.request_id}, "
                f"skill={skill_name}, waiting for user approval..."
            )
            
            # 等待用户响应（阻塞）
            await asyncio.wait_for(
                self._response_events[request.request_id].wait(),
                timeout=self.timeout
            )
            
            # 获取响应
            response = self._responses.pop(request.request_id)
            
            if response.rejected:
                request.status = DiffStatus.REJECTED
                logger.info(f"Skill diff rejected: {request.request_id}")
                return None
            
            if response.approved:
                request.status = DiffStatus.APPROVED
                request.response_content = response.content or new_content
                
                # 异步备份原文件
                asyncio.create_task(
                    self.backup_manager.backup(skill_path, old_content)
                )
                
                logger.info(
                    f"Skill diff approved: {request.request_id}, "
                    f"edited={response.content != new_content}"
                )
                return request.response_content
            
        except asyncio.TimeoutError:
            request.status = DiffStatus.EXPIRED
            logger.warning(f"Skill diff timeout: {request.request_id}")
            raise TimeoutError(f"等待用户确认超时 ({self.timeout}s)")
            
        finally:
            # 清理
            self._pending_requests.pop(request.request_id, None)
            self._response_events.pop(request.request_id, None)
    
    async def handle_response(self, response: SkillDiffResponse) -> bool:
        """
        处理前端返回的响应
        
        Args:
            response: 用户响应
            
        Returns:
            是否成功处理
        """
        request_id = response.request_id
        
        if request_id not in self._pending_requests:
            logger.warning(f"Unknown or expired request: {request_id}")
            return False
        
        if request_id not in self._response_events:
            logger.warning(f"Request already processed: {request_id}")
            return False
        
        # 存储响应并触发事件
        self._responses[request_id] = response
        self._response_events[request_id].set()
        
        logger.info(f"Skill diff response received: {request_id}, approved={response.approved}")
        return True
    
    async def _send_diff_request(self, request: SkillDiffRequest):
        """发送差异请求到前端"""
        await self.ws_manager.broadcast(
            event="skill:diff_request",
            data=request.to_dict()
        )
    
    def get_pending_requests(self) -> Dict[str, SkillDiffRequest]:
        """获取所有待处理的请求"""
        return self._pending_requests.copy()
    
    def cancel_request(self, request_id: str) -> bool:
        """取消请求"""
        if request_id not in self._pending_requests:
            return False
        
        request = self._pending_requests[request_id]
        request.status = DiffStatus.CANCELLED
        
        if request_id in self._response_events:
            self._response_events[request_id].set()
        
        logger.info(f"Skill diff cancelled: {request_id}")
        return True
```

### 4.2 backup.py

```python
import asyncio
from datetime import datetime
from pathlib import Path

from loguru import logger


class SkillBackupManager:
    """
    Skill 文件备份管理器
    
    备份格式: logs/skills/{YYYYMMDD}_{HHMMSS}_{skill_name}.md
    示例: logs/skills/20260301_143052_data_analysis.md
    """
    
    def __init__(self, backup_dir: Path):
        self.backup_dir = Path(backup_dir)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"SkillBackupManager initialized: {self.backup_dir}")
    
    async def backup(self, skill_path: Path, content: str) -> Path:
        """
        异步备份 Skill 文件
        
        Args:
            skill_path: 原文件路径
            content: 文件内容
            
        Returns:
            备份文件路径
        """
        # 在后台线程执行文件写入
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,  # 使用默认线程池
            self._do_backup,
            skill_path,
            content
        )
    
    def _do_backup(self, skill_path: Path, content: str) -> Path:
        """执行备份（同步方法）"""
        skill_name = Path(skill_path).stem
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        backup_filename = f"{timestamp}_{skill_name}.md"
        backup_path = self.backup_dir / backup_filename
        
        # 写入备份
        backup_path.write_text(content, encoding="utf-8")
        
        logger.info(
            f"Skill backed up: {skill_path.name} -> {backup_filename}, "
            f"size={len(content)} bytes"
        )
        return backup_path
    
    def list_backups(self, skill_name: Optional[str] = None) -> list[Path]:
        """
        列出备份文件
        
        Args:
            skill_name: 筛选特定技能名（可选）
            
        Returns:
            备份文件路径列表
        """
        if not self.backup_dir.exists():
            return []
        
        backups = sorted(self.backup_dir.glob("*.md"), reverse=True)
        
        if skill_name:
            backups = [b for b in backups if skill_name in b.name]
        
        return backups
    
    def get_backup_content(self, backup_path: Path) -> str:
        """读取备份文件内容"""
        return backup_path.read_text(encoding="utf-8")
```

## 5. WebSocket 处理器

### 5.1 websocket_handler.py

```python
from fastapi import WebSocket, WebSocketDisconnect
from loguru import logger

from .models import SkillDiffResponse
from .service import HumanInTheLoopService


class SkillDiffWebSocketHandler:
    """Skill Diff WebSocket 处理器"""
    
    def __init__(self, service: HumanInTheLoopService):
        self.service = service
    
    async def handle(self, websocket: WebSocket):
        """处理 WebSocket 连接"""
        await websocket.accept()
        logger.info(f"SkillDiff WebSocket connected: {websocket.client}")
        
        try:
            while True:
                # 接收前端消息
                message = await websocket.receive_json()
                
                event = message.get("event")
                data = message.get("data")
                
                if event == "skill:diff_response":
                    await self._handle_diff_response(data, websocket)
                elif event == "skill:diff_cancel":
                    await self._handle_diff_cancel(data, websocket)
                else:
                    await websocket.send_json({
                        "event": "error",
                        "data": {"message": f"Unknown event: {event}"}
                    })
                    
        except WebSocketDisconnect:
            logger.info(f"SkillDiff WebSocket disconnected: {websocket.client}")
        except Exception as e:
            logger.error(f"SkillDiff WebSocket error: {e}")
            await websocket.close()
    
    async def _handle_diff_response(self, data: dict, websocket: WebSocket):
        """处理差异响应"""
        try:
            response = SkillDiffResponse.from_dict(data)
            success = await self.service.handle_response(response)
            
            await websocket.send_json({
                "event": "skill:diff_ack",
                "data": {
                    "requestId": response.request_id,
                    "success": success
                }
            })
        except Exception as e:
            logger.error(f"Failed to handle diff response: {e}")
            await websocket.send_json({
                "event": "error",
                "data": {"message": str(e)}
            })
    
    async def _handle_diff_cancel(self, data: dict, websocket: WebSocket):
        """处理取消请求"""
        request_id = data.get("requestId")
        success = self.service.cancel_request(request_id)
        
        await websocket.send_json({
            "event": "skill:diff_cancel_ack",
            "data": {
                "requestId": request_id,
                "success": success
            }
        })
```

## 6. 与 Skill 系统的集成

### 6.1 Skill 修改拦截器

```python
from pathlib import Path
from backend.modules.human_in_the_loop.service import HumanInTheLoopService


class SkillManager:
    """Skill 管理器（扩展）"""
    
    def __init__(self, hitl_service: Optional[HumanInTheLoopService] = None):
        self.hitl_service = hitl_service
    
    async def write_skill(
        self,
        skill_name: str,
        content: str,
        author: str = "system",
        require_approval: bool = True
    ) -> bool:
        """
        写入 Skill 文件（支持 Human-in-the-Loop）
        
        Args:
            skill_name: 技能名称
            content: 新内容
            author: 作者
            require_approval: 是否需要人工确认
            
        Returns:
            是否成功写入
        """
        skill_path = self._get_skill_path(skill_name)
        
        # 读取原内容
        old_content = ""
        if skill_path.exists():
            old_content = skill_path.read_text(encoding="utf-8")
        
        # 如果内容相同，无需修改
        if old_content == content:
            logger.debug(f"Skill content unchanged: {skill_name}")
            return True
        
        # 如果需要人工确认
        if require_approval and self.hitl_service:
            try:
                final_content = await self.hitl_service.request_approval(
                    skill_name=skill_name,
                    skill_path=skill_path,
                    old_content=old_content,
                    new_content=content,
                    author=author
                )
                
                if final_content is None:
                    logger.info(f"Skill modification rejected: {skill_name}")
                    return False
                
                # 使用用户确认/编辑后的内容
                content = final_content
                
            except TimeoutError:
                logger.error(f"Skill modification timeout: {skill_name}")
                return False
        
        # 写入文件
        skill_path.write_text(content, encoding="utf-8")
        logger.info(f"Skill written: {skill_name}")
        return True
```

## 7. 配置

```python
# config.py
from pathlib import Path

HITL_CONFIG = {
    # 用户响应超时时间（秒）
    "timeout": 300,
    
    # 备份目录
    "backup_dir": Path("logs/skills"),
    
    # 最大并发请求数
    "max_concurrent": 10,
    
    # 是否默认启用人工确认
    "enabled_by_default": True,
}
```

## 8. 日志记录

```python
# 关键日志点
logger.info(f"Skill diff request sent: {request_id}")
logger.info(f"Skill diff approved: {request_id}")
logger.info(f"Skill diff rejected: {request_id}")
logger.info(f"Skill backed up: {skill_name} -> {backup_filename}")
logger.warning(f"Skill diff timeout: {request_id}")
logger.error(f"Skill modification rejected: {skill_name}")
```

---

**作者**: Kimi
**日期**: 2026-03-01
**版本**: 1.0
