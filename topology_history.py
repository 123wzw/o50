import json
import os
import time
from typing import Dict, List, Optional, Tuple
from collections import defaultdict, deque
from dataclasses import dataclass, asdict
from datetime import datetime
import numpy as np


@dataclass
class TopologyFeature:
    timestamp: float
    fault_category: str
    beta_0: int
    beta_1: int
    beta_2: int
    node_count: int
    edge_count: int
    critical_nodes_count: int
    cycles_detected: int
    connected_components: int
    query_id: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return asdict(self)


class TopologyHistoryManager:
    def __init__(self, storage_path: str = "topology_history.json", max_history: int = 1000):
        self.storage_path = storage_path
        self.max_history = max_history
        self.history: Dict[str, deque] = defaultdict(lambda: deque(maxlen=max_history))
        self._load_history()
    
    def _load_history(self):
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for category, items in data.items():
                        for item in items:
                            feature = TopologyFeature(**item)
                            self.history[category].append(feature)
                print(f"已加载 {len(data)} 类故障的历史数据，共 {sum(len(v) for v in self.history.values())} 条记录")
            except Exception as e:
                print(f"加载历史数据失败: {e}")
    
    def _save_history(self):
        try:
            data = {}
            for category, features in self.history.items():
                data[category] = [f.to_dict() for f in features]
            
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存历史数据失败: {e}")
    
    def add_feature(self, feature: TopologyFeature):
        category = feature.fault_category
        self.history[category].append(feature)
        self._save_history()
    
    def get_category_features(self, category: str) -> List[TopologyFeature]:
        return list(self.history.get(category, []))
    
    def get_all_categories(self) -> List[str]:
        return list(self.history.keys())
    
    def compute_statistics(self, category: str, 
                           feature_names: List[str] = None) -> Dict[str, Dict]:
        if feature_names is None:
            feature_names = ["beta_0", "beta_1", "beta_2", "cycles_detected", 
                           "connected_components", "node_count", "edge_count"]
        
        features = self.get_category_features(category)
        if len(features) < 5:
            return {}
        
        stats = {}
        for fname in feature_names:
            values = [getattr(f, fname) for f in features]
            if len(values) == 0:
                continue
            
            arr = np.array(values, dtype=float)
            stats[fname] = {
                "count": len(arr),
                "mean": float(np.mean(arr)),
                "std": float(np.std(arr)),
                "min": float(np.min(arr)),
                "max": float(np.max(arr)),
                "median": float(np.median(arr)),
                "p25": float(np.percentile(arr, 25)),
                "p75": float(np.percentile(arr, 75))
            }
        
        return stats
    
    def get_recent_features(self, category: str, n: int = 10) -> List[TopologyFeature]:
        features = self.get_category_features(category)
        return features[-n:] if len(features) >= n else features
    
    def clear_category(self, category: str):
        if category in self.history:
            del self.history[category]
            self._save_history()
    
    def clear_all(self):
        self.history.clear()
        if os.path.exists(self.storage_path):
            os.remove(self.storage_path)


def classify_fault_category(nodes: List[Dict], edges: List[Dict]) -> str:
    category_counts = defaultdict(int)
    
    for node in nodes:
        label = node.get("label", "")
        category = node.get("category", "")
        
        if category:
            category_counts[category] += 1
        elif label == "Fault":
            category_counts["fault"] += 1
        elif label == "Symptom":
            category_counts["symptom"] += 1
        elif label == "Maintenance":
            category_counts["maintenance"] += 1
        elif label == "Component":
            category_counts["component"] += 1
    
    if category_counts:
        return max(category_counts.items(), key=lambda x: x[1])[0]
    
    return "general"


def extract_topology_features(topology_result: Dict, nodes: List[Dict], 
                               edges: List[Dict], query_id: str = None) -> TopologyFeature:
    betti = topology_result.get("betti_numbers", {})
    
    return TopologyFeature(
        timestamp=time.time(),
        fault_category=classify_fault_category(nodes, edges),
        beta_0=betti.get("beta_0", 0),
        beta_1=betti.get("beta_1", 0),
        beta_2=betti.get("beta_2", 0),
        node_count=len(nodes),
        edge_count=len(edges),
        critical_nodes_count=len([n for n in topology_result.get("critical_nodes", []) 
                                  if n.get("is_critical", False)]),
        cycles_detected=topology_result.get("cycles_detected", 0),
        connected_components=topology_result.get("connected_components", 0),
        query_id=query_id
    )


def get_history_manager(storage_path: str = "topology_history.json", 
                        max_history: int = 1000) -> TopologyHistoryManager:
    return TopologyHistoryManager(storage_path, max_history)
