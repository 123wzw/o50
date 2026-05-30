import json
import time
import logging
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from enum import Enum
import asyncio
import aiohttp

from anomaly_detector import AnomalyEvent, AnomalyLevel

logger = logging.getLogger(__name__)


class AlertChannel(Enum):
    HTTP = "http"
    EMAIL = "email"
    SMS = "sms"
    WEBHOOK = "webhook"


@dataclass
class AlertConfig:
    channel: AlertChannel
    enabled: bool = True
    url: Optional[str] = None
    api_key: Optional[str] = None
    timeout: int = 10
    retry_count: int = 3
    retry_delay: int = 2


class AlertNotifier:
    def __init__(self, config: AlertConfig):
        self.config = config
        self.alert_history: List[Dict] = []
        self._session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def send_alert(self, anomaly: AnomalyEvent) -> bool:
        if not self.config.enabled:
            logger.info("报警通道已禁用，跳过发送")
            return False
        
        if self.config.channel == AlertChannel.HTTP or self.config.channel == AlertChannel.WEBHOOK:
            return await self._send_http_alert(anomaly)
        else:
            logger.warning(f"暂不支持的报警通道: {self.config.channel}")
            return False
    
    async def _send_http_alert(self, anomaly: AnomalyEvent) -> bool:
        if not self.config.url:
            logger.error("HTTP报警URL未配置")
            return False
        
        payload = self._build_alert_payload(anomaly)
        
        headers = {
            "Content-Type": "application/json",
            "X-Alert-Source": "aviation-maintenance-kb"
        }
        
        if self.config.api_key:
            headers["X-API-Key"] = self.config.api_key
        
        for attempt in range(self.config.retry_count):
            try:
                session = await self._get_session()
                async with session.post(
                    self.config.url,
                    json=payload,
                    headers=headers,
                    timeout=self.config.timeout
                ) as response:
                    status = response.status
                    
                    self._record_alert(anomaly, status, attempt + 1, 
                                     success=200 <= status < 300)
                    
                    if 200 <= status < 300:
                        logger.info(f"报警发送成功 (尝试 {attempt + 1}/{self.config.retry_count}): "
                                   f"事件ID={anomaly.event_id}, 状态码={status}")
                        return True
                    else:
                        response_text = await response.text()
                        logger.warning(f"报警发送失败 (尝试 {attempt + 1}/{self.config.retry_count}): "
                                      f"状态码={status}, 响应={response_text}")
                        
            except asyncio.TimeoutError:
                logger.error(f"报警发送超时 (尝试 {attempt + 1}/{self.config.retry_count})")
                self._record_alert(anomaly, 408, attempt + 1, success=False)
                
            except aiohttp.ClientError as e:
                logger.error(f"报警发送网络错误 (尝试 {attempt + 1}/{self.config.retry_count}): {e}")
                self._record_alert(anomaly, 500, attempt + 1, success=False)
                
            except Exception as e:
                logger.error(f"报警发送异常 (尝试 {attempt + 1}/{self.config.retry_count}): {e}")
                self._record_alert(anomaly, 500, attempt + 1, success=False)
            
            if attempt < self.config.retry_count - 1:
                await asyncio.sleep(self.config.retry_delay)
        
        logger.error(f"报警发送最终失败: 事件ID={anomaly.event_id}")
        return False
    
    def _build_alert_payload(self, anomaly: AnomalyEvent) -> Dict:
        return {
            "event_id": anomaly.event_id,
            "timestamp": anomaly.timestamp,
            "timestamp_str": time.strftime("%Y-%m-%d %H:%M:%S", 
                                          time.localtime(anomaly.timestamp)),
            "level": anomaly.level.value,
            "level_cn": "严重" if anomaly.level == AnomalyLevel.CRITICAL else "警告",
            "anomaly_type": anomaly.anomaly_type.value,
            "fault_category": anomaly.fault_category,
            "feature_name": anomaly.feature_name,
            "current_value": anomaly.current_value,
            "historical_mean": anomaly.historical_mean,
            "historical_std": anomaly.historical_std,
            "deviation_sigma": anomaly.deviation_sigma,
            "description": anomaly.description,
            "query_id": anomaly.query_id,
            "topology_snapshot": anomaly.topology_snapshot,
            "source": "aviation-maintenance-knowledge-graph",
            "threshold_config": {
                "sigma_threshold": 3.0,
                "cooldown_seconds": 300
            }
        }
    
    def _record_alert(self, anomaly: AnomalyEvent, status_code: int, 
                      attempt: int, success: bool):
        record = {
            "event_id": anomaly.event_id,
            "timestamp": time.time(),
            "status_code": status_code,
            "attempt": attempt,
            "success": success,
            "channel": self.config.channel.value,
            "url": self.config.url,
            "level": anomaly.level.value,
            "anomaly_type": anomaly.anomaly_type.value,
            "fault_category": anomaly.fault_category,
            "description": anomaly.description
        }
        self.alert_history.append(record)
    
    async def send_bulk_alerts(self, anomalies: List[AnomalyEvent]) -> List[bool]:
        results = []
        for anomaly in anomalies:
            result = await self.send_alert(anomaly)
            results.append(result)
        return results
    
    def get_alert_history(self, limit: int = 100) -> List[Dict]:
        return self.alert_history[-limit:] if len(self.alert_history) >= limit else self.alert_history
    
    def get_alert_statistics(self) -> Dict:
        total = len(self.alert_history)
        successful = sum(1 for a in self.alert_history if a["success"])
        failed = total - successful
        
        by_level = {}
        by_type = {}
        by_category = {}
        
        for record in self.alert_history:
            level = record["level"]
            atype = record["anomaly_type"]
            category = record["fault_category"]
            
            by_level[level] = by_level.get(level, 0) + 1
            by_type[atype] = by_type.get(atype, 0) + 1
            by_category[category] = by_category.get(category, 0) + 1
        
        return {
            "total_alerts": total,
            "successful": successful,
            "failed": failed,
            "success_rate": (successful / total * 100) if total > 0 else 0,
            "by_level": by_level,
            "by_type": by_type,
            "by_category": by_category
        }


class MockAlertNotifier(AlertNotifier):
    def __init__(self):
        super().__init__(AlertConfig(channel=AlertChannel.WEBHOOK, enabled=True))
        self.received_alerts: List[Dict] = []
    
    async def send_alert(self, anomaly: AnomalyEvent) -> bool:
        payload = self._build_alert_payload(anomaly)
        self.received_alerts.append(payload)
        self._record_alert(anomaly, 200, 1, success=True)
        logger.info(f"[MOCK] 已接收报警: {anomaly.event_id} - {anomaly.description}")
        return True


def get_alert_notifier(channel: AlertChannel = AlertChannel.WEBHOOK,
                       url: str = None,
                       api_key: str = None,
                       enabled: bool = True,
                       use_mock: bool = False) -> AlertNotifier:
    if use_mock:
        return MockAlertNotifier()
    
    config = AlertConfig(
        channel=channel,
        enabled=enabled,
        url=url,
        api_key=api_key
    )
    return AlertNotifier(config)
