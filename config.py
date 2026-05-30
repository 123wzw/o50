from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "password"
    NEO4J_DATABASE: str = "neo4j"
    
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    
    MAX_PATH_LENGTH: int = 5
    TOP_KEYWORDS: int = 10
    PERSISTENCE_THRESHOLD: float = 0.5
    
    ALERT_ENABLED: bool = True
    ALERT_CHANNEL: str = "webhook"
    ALERT_WEBHOOK_URL: str = "http://localhost:9090/webhook/alert"
    ALERT_API_KEY: str = ""
    ALERT_SIGMA_THRESHOLD: float = 3.0
    ALERT_MIN_HISTORY_SAMPLES: int = 10
    ALERT_USE_MOCK: bool = True
    
    HISTORY_STORAGE_PATH: str = "topology_history.json"
    HISTORY_MAX_RECORDS: int = 1000
    
    AVIATION_KEYWORDS: List[str] = [
        "发动机", "引擎", "涡轮", "风扇", "压气机", "燃烧室", "涡轮叶片",
        "起落架", "轮子", "刹车", "轮胎", "减震",
        "液压", "油泵", "阀门", "管路",
        "电子", "航电", "传感器", "控制器", "计算机",
        "燃油", "油箱", "油泵", "喷嘴",
        "空调", "增压", "气滤",
        "导航", "雷达", "通讯", "GPS",
        "故障", "异常", "失效", "损坏", "泄漏", "振动", "噪音",
        "过热", "冒烟", "着火", "无法启动", "停机",
        "警告", "报警", "指示灯", "代码",
        "维修", "更换", "检查", "校准", "测试"
    ]
    
    class Config:
        env_file = ".env"


settings = Settings()
