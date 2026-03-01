"""Human-in-the-Loop 与 Skill 系统的集成辅助模块

使用示例:
    from backend.modules.human_in_the_loop.skill_integration import SkillWithHITL
    
    skill_manager = SkillWithHITL(hitl_service)
    await skill_manager.write_skill(
        skill_name="cost_allocation",
        content=new_content,
        require_approval=True  # 启用人工确认
    )
"""

from pathlib import Path
from typing import Optional

from loguru import logger

from .service import HumanInTheLoopService


class SkillWithHITL:
    """支持 Human-in-the-Loop 的 Skill 管理器"""
    
    def __init__(
        self,
        hitl_service: HumanInTheLoopService,
        skills_dir: Path = None
    ):
        self.hitl_service = hitl_service
        self.skills_dir = skills_dir or Path("skills")
    
    def _get_skill_path(self, skill_name: str) -> Path:
        """获取技能文件路径"""
        return self.skills_dir / f"{skill_name}.md"
    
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
        skill_path.parent.mkdir(parents=True, exist_ok=True)
        skill_path.write_text(content, encoding="utf-8")
        logger.info(f"Skill written: {skill_name}")
        return True
    
    async def read_skill(self, skill_name: str) -> Optional[str]:
        """读取 Skill 内容"""
        skill_path = self._get_skill_path(skill_name)
        if not skill_path.exists():
            return None
        return skill_path.read_text(encoding="utf-8")
    
    async def delete_skill(self, skill_name: str) -> bool:
        """删除 Skill"""
        skill_path = self._get_skill_path(skill_name)
        if not skill_path.exists():
            return False
        
        # 先备份再删除
        if self.hitl_service:
            old_content = skill_path.read_text(encoding="utf-8")
            await self.hitl_service.backup_manager.backup(skill_path, old_content)
        
        skill_path.unlink()
        logger.info(f"Skill deleted: {skill_name}")
        return True
