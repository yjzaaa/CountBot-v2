"""Human-in-the-Loop 核心服务"""

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional, Callable, Any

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
        websocket_manager: Any,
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
        
        logger.info(f"HumanInTheLoopService initialized, backup_dir={backup_dir}, timeout={timeout}s")
    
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
                if old_content:  # 只在有原内容时备份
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
        if self.ws_manager:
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
