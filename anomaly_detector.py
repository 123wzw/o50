import time
import uuid
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import numpy as np

from topology_history import TopologyHistoryManager, TopologyFeature


class AnomalyLevel(Enum):
    WARNING = "warning"
    CRITICAL = "critical"
    INFO = "info"


class AnomalyType(Enum):
    TOPOLOGY_DEVIATION = "topology_deviation"
    BETA_1_ABNORMAL = "beta_1_abnormal"
    BETA_2_ABNORMAL = "beta_2_abnormal"
    CYCLE_COUNT_ABNORMAL = "cycle_count_abnormal"
    CONNECTED_COMPONENTS_ABNORMAL = "connected_components_abnormal"


@dataclass
class AnomalyEvent:
    event_id: str
    timestamp: float
    level: AnomalyLevel
    anomaly_type: AnomalyType
    fault_category: str
    feature_name: str
    current_value: float
    historical_mean: float
    historical_std: float
    deviation_sigma: float
    description: str
    topology_snapshot: Dict
    query_id: Optional[str] = None
    
    def to_dict(self) -> Dict:
        data = asdict(self)
        data["level"] = self.level.value
        data["anomaly_type"] = self.anomaly_type.value
        return data


class AnomalyDetector:
    def __init__(self, history_manager: TopologyHistoryManager, 
                 sigma_threshold: float = 3.0,
                 min_history_samples: int = 10):
        self.history_manager = history_manager
        self.sigma_threshold = sigma_threshold
        self.min_history_samples = min_history_samples
        self.anomaly_events: List[AnomalyEvent] = []
        self.cooldown_period: Dict[str, float] = {}
        
        self.monitored_features = [
            ("beta_1", AnomalyType.BETA_1_ABNORMAL, "一维孔洞数（环数）"),
            ("beta_2", AnomalyType.BETA_2_ABNORMAL, "二维孔洞数"),
            ("cycles_detected", AnomalyType.CYCLE_COUNT_ABNORMAL, "检测到的环路数"),
            ("connected_components", AnomalyType.CONNECTED_COMPONENTS_ABNORMAL, "连通分量数"),
        ]
    
    def detect_anomalies(self, current_feature: TopologyFeature,
                         topology_result: Dict) -> List[AnomalyEvent]:
        category = current_feature.fault_category
        anomalies = []
        
        stats = self.history_manager.compute_statistics(category)
        if not stats:
            return anomalies
        
        for feature_name, anomaly_type, description in self.monitored_features:
            if feature_name not in stats:
                continue
            
            current_value = getattr(current_feature, feature_name)
            mean = stats[feature_name]["mean"]
            std = stats[feature_name]["std"]
            count = stats[feature_name]["count"]
            
            if count < self.min_history_samples:
                continue
            
            if std == 0:
                if current_value != mean:
                    deviation = float('inf')
                else:
                    continue
            else:
                deviation = abs(current_value - mean) / std
            
            if deviation >= self.sigma_threshold:
                cooldown_key = f"{category}_{feature_name}"
                now = time.time()
                if cooldown_key in self.cooldown_period:
                    if now - self.cooldown_period[cooldown_key] < 300:
                        continue
                
                self.cooldown_period[cooldown_key] = now
                
                level = AnomalyLevel.CRITICAL if deviation >= 5.0 else AnomalyLevel.WARNING
                
                desc = (f"{description}当前值 {current_value} 偏离历史均值 "
                        f"{mean:.2f} 达 {deviation:.2f}σ (阈值: {self.sigma_threshold}σ)")
                
                if std == 0:
                    desc = (f"{description}当前值 {current_value} 与历史恒定值 {mean} 不符，"
                            f"偏离超过 {self.sigma_threshold}σ")
                
                anomaly = AnomalyEvent(
                    event_id=str(uuid.uuid4()),
                    timestamp=time.time(),
                    level=level,
                    anomaly_type=anomaly_type,
                    fault_category=category,
                    feature_name=feature_name,
                    current_value=float(current_value),
                    historical_mean=float(mean),
                    historical_std=float(std),
                    deviation_sigma=float(deviation),
                    description=desc,
                    topology_snapshot={
                        "betti_numbers": topology_result.get("betti_numbers", {}),
                        "node_count": current_feature.node_count,
                        "edge_count": current_feature.edge_count,
                        "critical_nodes": topology_result.get("critical_nodes", [])[:5]
                    },
                    query_id=current_feature.query_id
                )
                
                anomalies.append(anomaly)
                self.anomaly_events.append(anomaly)
        
        if len(anomalies) >= 2:
            topology_anomaly = AnomalyEvent(
                event_id=str(uuid.uuid4()),
                timestamp=time.time(),
                level=AnomalyLevel.CRITICAL,
                anomaly_type=AnomalyType.TOPOLOGY_DEVIATION,
                fault_category=category,
                feature_name="multiple_features",
                current_value=float(len(anomalies)),
                historical_mean=0.0,
                historical_std=1.0,
                deviation_sigma=float(len(anomalies)) * self.sigma_threshold,
                description=f"检测到 {len(anomalies)} 项拓扑特征异常，可能存在新型故障模式",
                topology_snapshot={
                    "betti_numbers": topology_result.get("betti_numbers", {}),
                    "node_count": current_feature.node_count,
                    "edge_count": current_feature.edge_count,
                    "anomaly_count": len(anomalies)
                },
                query_id=current_feature.query_id
            )
            anomalies.insert(0, topology_anomaly)
            self.anomaly_events.append(topology_anomaly)
        
        return anomalies
    
    def get_recent_anomalies(self, category: str = None, 
                              limit: int = 50) -> List[AnomalyEvent]:
        events = self.anomaly_events
        if category:
            events = [e for e in events if e.fault_category == category]
        return events[-limit:] if len(events) >= limit else events
    
    def get_anomaly_statistics(self) -> Dict:
        stats = {
            "total_anomalies": len(self.anomaly_events),
            "by_level": {},
            "by_type": {},
            "by_category": {}
        }
        
        for event in self.anomaly_events:
            level = event.level.value
            atype = event.anomaly_type.value
            category = event.fault_category
            
            stats["by_level"][level] = stats["by_level"].get(level, 0) + 1
            stats["by_type"][atype] = stats["by_type"].get(atype, 0) + 1
            stats["by_category"][category] = stats["by_category"].get(category, 0) + 1
        
        return stats
    
    def analyze_topology_trend(self, category: str, 
                                feature_name: str,
                                window_size: int = 10) -> Dict:
        features = self.history_manager.get_recent_features(category, window_size)
        if len(features) < 5:
            return {}
        
        values = [getattr(f, feature_name) for f in features]
        timestamps = [f.timestamp for f in features]
        
        arr = np.array(values, dtype=float)
        
        trend = "stable"
        if len(arr) >= 5:
            slope = np.polyfit(range(len(arr)), arr, 1)[0]
            if slope > 0.5:
                trend = "increasing"
            elif slope < -0.5:
                trend = "decreasing"
        
        recent_avg = np.mean(arr[-5:]) if len(arr) >= 5 else np.mean(arr)
        earlier_avg = np.mean(arr[:-5]) if len(arr) >= 5 else np.mean(arr)
        
        change_pct = ((recent_avg - earlier_avg) / earlier_avg * 100) if earlier_avg != 0 else 0
        
        return {
            "feature": feature_name,
            "trend": trend,
            "slope": float(slope) if 'slope' in locals() else 0.0,
            "recent_average": float(recent_avg),
            "earlier_average": float(earlier_avg),
            "change_percent": float(change_pct),
            "values": [float(v) for v in values],
            "timestamps": timestamps,
            "window_size": len(values)
        }


def get_anomaly_detector(history_manager: TopologyHistoryManager,
                         sigma_threshold: float = 3.0,
                         min_history_samples: int = 10) -> AnomalyDetector:
    return AnomalyDetector(history_manager, sigma_threshold, min_history_samples)
