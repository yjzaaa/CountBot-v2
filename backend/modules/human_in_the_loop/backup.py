"""Skill 文件备份管理器"""

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Optional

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
