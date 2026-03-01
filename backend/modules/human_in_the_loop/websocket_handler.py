"""Human-in-the-Loop WebSocket 处理器"""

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
                elif event == "skill:diff_ping":
                    await self._handle_ping(data, websocket)
                else:
                    await websocket.send_json({
                        "event": "error",
                        "data": {"code": "UNKNOWN_EVENT", "message": f"Unknown event: {event}"}
                    })
                    
        except WebSocketDisconnect:
            logger.info(f"SkillDiff WebSocket disconnected: {websocket.client}")
        except Exception as e:
            logger.error(f"SkillDiff WebSocket error: {e}")
            try:
                await websocket.close()
            except:
                pass
    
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
                "data": {"code": "INVALID_RESPONSE", "message": str(e)}
            })
    
    async def _handle_diff_cancel(self, data: dict, websocket: WebSocket):
        """处理取消请求"""
        try:
            request_id = data.get("requestId")
            success = self.service.cancel_request(request_id)
            
            await websocket.send_json({
                "event": "skill:diff_cancel_ack",
                "data": {
                    "requestId": request_id,
                    "success": success
                }
            })
        except Exception as e:
            logger.error(f"Failed to handle cancel: {e}")
            await websocket.send_json({
                "event": "error",
                "data": {"code": "CANCEL_FAILED", "message": str(e)}
            })
    
    async def _handle_ping(self, data: dict, websocket: WebSocket):
        """处理心跳"""
        await websocket.send_json({
            "event": "skill:diff_pong",
            "data": {"timestamp": data.get("timestamp")}
        })
