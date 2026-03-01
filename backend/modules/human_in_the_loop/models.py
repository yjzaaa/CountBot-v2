"""Human-in-the-Loop 数据模型"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


class DiffStatus(Enum):
    """差异请求状态"""
    PENDING = "pending"      # 等待用户确认
    APPROVED = "approved"    # 用户已确认
    REJECTED = "rejected"    # 用户已拒绝
    EXPIRED = "expired"      # 超时过期
    CANCELLED = "cancelled"  # 被取消


@dataclass
class SkillDiffRequest:
    """Skill 修改请求"""
    skill_name: str
    skill_path: str
    old_content: str
    new_content: str
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=datetime.now)
    author: str = "system"
    status: DiffStatus = field(default=DiffStatus.PENDING)
    response_content: Optional[str] = None  # 用户编辑后的内容
    
    def to_dict(self) -> dict:
        """转换为字典（用于 WebSocket 传输）"""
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
        """从字典创建响应对象"""
        return cls(
            request_id=data["requestId"],
            approved=data["approved"],
            content=data.get("content"),
            rejected=data.get("rejected", False)
        )
