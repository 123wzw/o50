from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Dict, Optional
import logging
import time
import uuid
import asyncio

from config import settings
from nlp_module import get_keyword_extractor
from topology_analyzer import get_topology_analyzer
from graph_database import get_graph_database_client
from topology_history import get_history_manager, extract_topology_features
from anomaly_detector import get_anomaly_detector, AnomalyEvent
from alert_notifier import get_alert_notifier, AlertChannel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="航空维修知识图谱查询API",
    description="基于自然语言和拓扑数据分析的航空维修知识图谱查询系统",
    version="1.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

keyword_extractor = get_keyword_extractor(settings.AVIATION_KEYWORDS)
topology_analyzer = get_topology_analyzer(settings.PERSISTENCE_THRESHOLD)
graph_db = get_graph_database_client(
    settings.NEO4J_URI,
    settings.NEO4J_USER,
    settings.NEO4J_PASSWORD,
    settings.NEO4J_DATABASE
)

history_manager = get_history_manager(
    settings.HISTORY_STORAGE_PATH,
    settings.HISTORY_MAX_RECORDS
)

anomaly_detector = get_anomaly_detector(
    history_manager,
    settings.ALERT_SIGMA_THRESHOLD,
    settings.ALERT_MIN_HISTORY_SAMPLES
)

alert_notifier = get_alert_notifier(
    channel=AlertChannel(settings.ALERT_CHANNEL),
    url=settings.ALERT_WEBHOOK_URL,
    api_key=settings.ALERT_API_KEY,
    enabled=settings.ALERT_ENABLED,
    use_mock=settings.ALERT_USE_MOCK
)


class FaultQueryRequest(BaseModel):
    description: str = Field(..., description="故障现象的自然语言描述")
    max_path_length: Optional[int] = Field(5, description="最大路径长度")
    top_keywords: Optional[int] = Field(10, description="提取关键词数量")
    enable_topology_analysis: Optional[bool] = Field(True, description="是否启用拓扑分析")


class KeywordResponse(BaseModel):
    keyword: str
    weight: float
    is_domain: bool
    category: str


class GraphNode(BaseModel):
    id: str
    name: Optional[str]
    label: Optional[str]
    description: Optional[str]
    matched_keyword: Optional[str]


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    relation: str
    weight: float


class TopologyFeatures(BaseModel):
    betti_numbers: Dict[str, int]
    persistence_diagram: List[Dict]
    critical_nodes: List[Dict]
    connected_components: int
    cycles_detected: int


class KeyPath(BaseModel):
    path: List[str]
    length: int
    edges: List[Dict]
    total_weight: float
    avg_weight: float


class AnomalyInfo(BaseModel):
    event_id: str
    level: str
    anomaly_type: str
    fault_category: str
    feature_name: str
    current_value: float
    historical_mean: float
    deviation_sigma: float
    description: str
    alert_sent: bool


class FaultQueryResponse(BaseModel):
    success: bool
    query: str
    processing_time: float
    query_id: str
    keywords: List[KeywordResponse]
    matched_nodes: List[GraphNode]
    subgraph: Dict[str, List]
    topology_analysis: Optional[TopologyFeatures]
    key_paths: List[KeyPath]
    fault_chains: List[Dict]
    recommendations: List[str]
    anomaly_detected: bool
    anomalies: List[AnomalyInfo]
    historical_stats: Optional[Dict]


class HealthResponse(BaseModel):
    status: str
    database_connected: bool
    anomaly_detection_enabled: bool
    alert_enabled: bool
    alert_channel: str
    history_records: int
    version: str


@app.get("/health", response_model=HealthResponse)
async def health_check():
    total_records = sum(
        len(history_manager.get_category_features(cat)) 
        for cat in history_manager.get_all_categories()
    )
    
    return HealthResponse(
        status="ok",
        database_connected=graph_db.is_connected(),
        anomaly_detection_enabled=settings.ALERT_ENABLED,
        alert_enabled=settings.ALERT_ENABLED,
        alert_channel=settings.ALERT_CHANNEL,
        history_records=total_records,
        version="1.1.0"
    )


@app.post("/api/query/fault", response_model=FaultQueryResponse)
async def query_fault_knowledge(request: FaultQueryRequest, background_tasks: BackgroundTasks):
    start_time = time.time()
    query_id = str(uuid.uuid4())
    logger.info(f"Received fault query [{query_id}]: {request.description}")
    
    try:
        keywords = keyword_extractor.extract_keywords(
            request.description,
            top_k=request.top_keywords
        )
        logger.info(f"Extracted {len(keywords)} keywords")
        
        keyword_list = [k["keyword"] for k in keywords]
        
        matched_nodes = graph_db.search_nodes_by_keywords(
            keyword_list,
            limit=30
        )
        logger.info(f"Found {len(matched_nodes)} matched nodes")
        
        node_ids = [node.get("id") for node in matched_nodes if node.get("id")]
        
        subgraph = {"nodes": [], "edges": []}
        if node_ids:
            subgraph = graph_db.get_neighbor_nodes(
                node_ids,
                max_depth=2,
                limit=100
            )
            logger.info(f"Subgraph has {len(subgraph['nodes'])} nodes and {len(subgraph['edges'])} edges")
        
        topology_features = None
        key_paths = []
        anomalies = []
        historical_stats = None
        
        if request.enable_topology_analysis and len(subgraph["nodes"]) > 0:
            topology_features = topology_analyzer.analyze_graph_topology(
                subgraph["nodes"],
                subgraph["edges"]
            )
            
            critical_node_ids = [
                n["node_id"] for n in topology_features["critical_nodes"] 
                if n["is_critical"]
            ]
            
            if len(critical_node_ids) >= 2:
                key_paths = topology_analyzer.find_key_paths(
                    subgraph["nodes"],
                    subgraph["edges"],
                    start_nodes=[critical_node_ids[0]] if critical_node_ids else [],
                    end_nodes=critical_node_ids[1:],
                    max_path_length=request.max_path_length
                )
            
            current_feature = extract_topology_features(
                topology_features,
                subgraph["nodes"],
                subgraph["edges"],
                query_id=query_id
            )
            
            category = current_feature.fault_category
            historical_stats = history_manager.compute_statistics(category)
            
            if settings.ALERT_ENABLED:
                anomalies = anomaly_detector.detect_anomalies(
                    current_feature,
                    topology_features
                )
                
                if anomalies:
                    logger.warning(f"检测到 {len(anomalies)} 个拓扑异常!")
                    background_tasks.add_task(
                        send_anomaly_alerts,
                        anomalies
                    )
            
            history_manager.add_feature(current_feature)
            logger.info(f"已记录拓扑特征: category={category}, beta_1={current_feature.beta_1}")
        
        fault_result = graph_db.get_fault_chain(keyword_list, max_depth=2)
        fault_chains = fault_result.get("fault_chains", [])
        
        recommendations = generate_recommendations(keywords, topology_features, fault_chains)
        
        anomaly_infos = []
        for anomaly in anomalies:
            anomaly_infos.append(AnomalyInfo(
                event_id=anomaly.event_id,
                level=anomaly.level.value,
                anomaly_type=anomaly.anomaly_type.value,
                fault_category=anomaly.fault_category,
                feature_name=anomaly.feature_name,
                current_value=anomaly.current_value,
                historical_mean=anomaly.historical_mean,
                deviation_sigma=anomaly.deviation_sigma,
                description=anomaly.description,
                alert_sent=settings.ALERT_ENABLED
            ))
        
        processing_time = time.time() - start_time
        
        return FaultQueryResponse(
            success=True,
            query=request.description,
            processing_time=round(processing_time, 4),
            query_id=query_id,
            keywords=keywords,
            matched_nodes=[GraphNode(**node) for node in matched_nodes[:20]],
            subgraph=subgraph,
            topology_analysis=TopologyFeatures(**topology_features) if topology_features else None,
            key_paths=[KeyPath(**path) for path in key_paths[:10]],
            fault_chains=fault_chains[:5],
            recommendations=recommendations,
            anomaly_detected=len(anomalies) > 0,
            anomalies=anomaly_infos,
            historical_stats=historical_stats if historical_stats else None
        )
        
    except Exception as e:
        logger.error(f"Query error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


async def send_anomaly_alerts(anomalies: List[AnomalyEvent]):
    try:
        results = await alert_notifier.send_bulk_alerts(anomalies)
        success_count = sum(1 for r in results if r)
        logger.info(f"报警发送完成: {success_count}/{len(anomalies)} 成功")
    except Exception as e:
        logger.error(f"报警发送异常: {e}")


@app.post("/api/extract-keywords")
async def extract_keywords_endpoint(request: FaultQueryRequest):
    try:
        keywords = keyword_extractor.extract_keywords(
            request.description,
            top_k=request.top_keywords
        )
        return {
            "success": True,
            "query": request.description,
            "keywords": keywords
        }
    except Exception as e:
        logger.error(f"Keyword extraction error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/nodes/search")
async def search_nodes(keyword: str, label: Optional[str] = None, limit: int = 20):
    try:
        labels = [label] if label else None
        nodes = graph_db.search_nodes_by_keywords(
            [keyword],
            node_labels=labels,
            limit=limit
        )
        return {
            "success": True,
            "keyword": keyword,
            "nodes": nodes
        }
    except Exception as e:
        logger.error(f"Node search error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/topology/analyze")
async def analyze_topology(nodes: List[Dict], edges: List[Dict]):
    try:
        result = topology_analyzer.analyze_graph_topology(nodes, edges)
        return {
            "success": True,
            "topology_analysis": result
        }
    except Exception as e:
        logger.error(f"Topology analysis error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/anomaly/history")
async def get_anomaly_history(category: Optional[str] = None, limit: int = 50):
    try:
        anomalies = anomaly_detector.get_recent_anomalies(category, limit)
        return {
            "success": True,
            "category": category,
            "count": len(anomalies),
            "anomalies": [a.to_dict() for a in anomalies]
        }
    except Exception as e:
        logger.error(f"Get anomaly history error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/anomaly/statistics")
async def get_anomaly_statistics():
    try:
        anomaly_stats = anomaly_detector.get_anomaly_statistics()
        alert_stats = alert_notifier.get_alert_statistics()
        return {
            "success": True,
            "anomaly_statistics": anomaly_stats,
            "alert_statistics": alert_stats,
            "categories": history_manager.get_all_categories()
        }
    except Exception as e:
        logger.error(f"Get anomaly statistics error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/history/statistics")
async def get_history_statistics(category: Optional[str] = None):
    try:
        if category:
            stats = history_manager.compute_statistics(category)
            if not stats:
                return {
                    "success": True,
                    "category": category,
                    "note": "历史样本不足（需要至少5个）",
                    "statistics": None
                }
            return {
                "success": True,
                "category": category,
                "statistics": stats,
                "sample_count": len(history_manager.get_category_features(category))
            }
        else:
            result = {}
            for cat in history_manager.get_all_categories():
                stats = history_manager.compute_statistics(cat)
                if stats:
                    result[cat] = stats
            return {
                "success": True,
                "categories": history_manager.get_all_categories(),
                "statistics": result
            }
    except Exception as e:
        logger.error(f"Get history statistics error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/history/trend")
async def get_topology_trend(category: str, feature: str = "beta_1", window_size: int = 10):
    try:
        trend = anomaly_detector.analyze_topology_trend(category, feature, window_size)
        if not trend:
            return {
                "success": True,
                "category": category,
                "feature": feature,
                "note": "历史样本不足（需要至少5个）",
                "trend": None
            }
        return {
            "success": True,
            "category": category,
            "feature": feature,
            "trend": trend
        }
    except Exception as e:
        logger.error(f"Get topology trend error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/alert/test")
async def send_test_alert():
    try:
        from anomaly_detector import AnomalyEvent, AnomalyLevel, AnomalyType
        test_anomaly = AnomalyEvent(
            event_id=str(uuid.uuid4()),
            timestamp=time.time(),
            level=AnomalyLevel.WARNING,
            anomaly_type=AnomalyType.BETA_1_ABNORMAL,
            fault_category="test",
            feature_name="beta_1",
            current_value=10.0,
            historical_mean=2.0,
            historical_std=1.0,
            deviation_sigma=8.0,
            description="测试报警：一维孔洞数当前值10偏离历史均值2达8σ",
            topology_snapshot={"test": True}
        )
        
        success = await alert_notifier.send_alert(test_anomaly)
        
        return {
            "success": True,
            "alert_sent": success,
            "event_id": test_anomaly.event_id,
            "channel": settings.ALERT_CHANNEL,
            "mock_mode": settings.ALERT_USE_MOCK
        }
    except Exception as e:
        logger.error(f"Send test alert error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.delete("/api/history/clear")
async def clear_history(category: Optional[str] = None):
    try:
        if category:
            history_manager.clear_category(category)
            return {
                "success": True,
                "message": f"已清除类别 '{category}' 的历史数据"
            }
        else:
            history_manager.clear_all()
            return {
                "success": True,
                "message": "已清除所有历史数据"
            }
    except Exception as e:
        logger.error(f"Clear history error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def generate_recommendations(keywords: List[Dict], 
                              topology_features: Optional[Dict],
                              fault_chains: List[Dict]) -> List[str]:
    recommendations = []
    
    domain_keywords = [k for k in keywords if k["is_domain"]]
    fault_keywords = [k for k in domain_keywords if k["category"] == "fault"]
    
    if fault_keywords:
        recommendations.append(
            f"检测到故障关键词: {', '.join([k['keyword'] for k in fault_keywords[:3]])}，建议进行相关系统检查"
        )
    
    if topology_features:
        critical_nodes = topology_features.get("critical_nodes", [])
        critical_count = len([n for n in critical_nodes if n.get("is_critical")])
        if critical_count > 0:
            recommendations.append(
                f"拓扑分析发现 {critical_count} 个关键节点，建议重点关注这些节点的关联关系"
            )
        
        cycles = topology_features.get("cycles_detected", 0)
        if cycles > 0:
            recommendations.append(
                f"检测到 {cycles} 个环路结构，可能存在循环故障传播路径"
            )
    
    if fault_chains:
        max_chain = max(fault_chains, key=lambda x: x.get("length", 0))
        if max_chain.get("length", 0) >= 3:
            recommendations.append(
                f"发现长故障传播链路（长度: {max_chain['length']}），建议排查链式故障"
            )
    
    component_keywords = [k for k in domain_keywords if k["category"] in ["engine", "hydraulic", "avionics"]]
    if component_keywords:
        for comp in component_keywords[:2]:
            cat_map = {
                "engine": "发动机系统",
                "hydraulic": "液压系统",
                "avionics": "航电系统",
                "landing_gear": "起落架系统",
                "fuel": "燃油系统"
            }
            system = cat_map.get(comp["category"], "相关系统")
            recommendations.append(
                f"建议检查{system}的相关组件和连接"
            )
    
    if not recommendations:
        recommendations.append("未检测到明显故障模式，建议进行常规维护检查")
    
    return recommendations


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=True
    )
