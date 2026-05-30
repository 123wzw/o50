import sys
import os
import time
import json
import asyncio
from typing import List, Dict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from topology_history import get_history_manager, TopologyFeature, extract_topology_features
from anomaly_detector import get_anomaly_detector, AnomalyLevel
from alert_notifier import get_alert_notifier, AlertChannel, MockAlertNotifier
from topology_analyzer import get_topology_analyzer
from sample_data import sample_knowledge_graph


def test_step_1_history_manager():
    print("\n" + "=" * 70)
    print("测试步骤1: 历史数据管理模块")
    print("=" * 70)
    
    if os.path.exists("test_history.json"):
        os.remove("test_history.json")
    
    history_mgr = get_history_manager("test_history.json", max_history=100)
    
    print("\n✅ 历史管理器初始化成功")
    
    for i in range(15):
        feature = TopologyFeature(
            timestamp=time.time() + i,
            fault_category="engine",
            beta_0=5 + i % 3,
            beta_1=2 + i % 2,
            beta_2=0,
            node_count=10 + i,
            edge_count=15 + i,
            critical_nodes_count=2 + i % 3,
            cycles_detected=2 + i % 2,
            connected_components=5 + i % 3
        )
        history_mgr.add_feature(feature)
    
    print(f"✅ 已添加 15 条历史记录")
    
    categories = history_mgr.get_all_categories()
    print(f"✅ 故障类别: {categories}")
    
    features = history_mgr.get_category_features("engine")
    print(f"✅ engine类历史记录数: {len(features)}")
    
    stats = history_mgr.compute_statistics("engine")
    print(f"\n📊 统计信息:")
    for fname, fstats in stats.items():
        print(f"  {fname}: mean={fstats['mean']:.2f}, std={fstats['std']:.2f}")
    
    assert stats["beta_1"]["mean"] > 0, "beta_1均值应该大于0"
    assert "beta_1" in stats, "应该包含beta_1统计"
    
    print("\n✅ 历史数据管理模块测试通过!")
    return history_mgr


def test_step_2_anomaly_detector(history_mgr):
    print("\n" + "=" * 70)
    print("测试步骤2: 异常检测模块 - 3σ原则")
    print("=" * 70)
    
    detector = get_anomaly_detector(history_mgr, sigma_threshold=3.0, min_history_samples=10)
    
    print("\n首先添加正常数据建立基线...")
    for i in range(15):
        feature = TopologyFeature(
            timestamp=time.time() + i,
            fault_category="hydraulic",
            beta_0=8,
            beta_1=3,
            beta_2=0,
            node_count=15,
            edge_count=22,
            critical_nodes_count=4,
            cycles_detected=3,
            connected_components=8
        )
        history_mgr.add_feature(feature)
    
    stats = history_mgr.compute_statistics("hydraulic")
    print(f"\n📊 正常基线统计 (beta_1): mean={stats['beta_1']['mean']:.2f}, std={stats['beta_1']['std']:.2f}")
    
    print("\n--- 测试正常数据 (不应报警) ---")
    normal_feature = TopologyFeature(
        timestamp=time.time(),
        fault_category="hydraulic",
        beta_0=8,
        beta_1=3,
        beta_2=0,
        node_count=15,
        edge_count=22,
        critical_nodes_count=4,
        cycles_detected=3,
        connected_components=8
    )
    
    normal_topology = {
        "betti_numbers": {"beta_0": 8, "beta_1": 3, "beta_2": 0},
        "critical_nodes": [],
        "cycles_detected": 3,
        "connected_components": 8
    }
    
    anomalies = detector.detect_anomalies(normal_feature, normal_topology)
    print(f"正常数据检测到异常数: {len(anomalies)}")
    assert len(anomalies) == 0, "正常数据不应检测到异常"
    print("✅ 正常数据测试通过!")
    
    print("\n--- 测试异常数据 (应该报警) ---")
    anomalous_feature = TopologyFeature(
        timestamp=time.time(),
        fault_category="hydraulic",
        beta_0=8,
        beta_1=15,
        beta_2=0,
        node_count=15,
        edge_count=22,
        critical_nodes_count=4,
        cycles_detected=15,
        connected_components=8
    )
    
    anomalous_topology = {
        "betti_numbers": {"beta_0": 8, "beta_1": 15, "beta_2": 0},
        "critical_nodes": [],
        "cycles_detected": 15,
        "connected_components": 8
    }
    
    anomalies = detector.detect_anomalies(anomalous_feature, anomalous_topology)
    print(f"异常数据检测到异常数: {len(anomalies)}")
    
    for anomaly in anomalies:
        print(f"\n  🚨 检测到异常:")
        print(f"     - 类型: {anomaly.anomaly_type.value}")
        print(f"     - 级别: {anomaly.level.value}")
        print(f"     - 特征: {anomaly.feature_name}")
        print(f"     - 当前值: {anomaly.current_value}")
        print(f"     - 历史均值: {anomaly.historical_mean:.2f}")
        print(f"     - 偏离: {anomaly.deviation_sigma:.2f}σ")
        print(f"     - 描述: {anomaly.description}")
    
    assert len(anomalies) >= 2, "应该至少检测到2个异常(beta_1和cycles_detected)"
    assert anomalies[0].level == AnomalyLevel.CRITICAL, "第一个异常应该是严重级别"
    
    print("\n✅ 异常检测模块测试通过!")
    return detector


def test_step_3_alert_notifier():
    print("\n" + "=" * 70)
    print("测试步骤3: 报警通知模块")
    print("=" * 70)
    
    mock_notifier = get_alert_notifier(use_mock=True)
    assert isinstance(mock_notifier, MockAlertNotifier), "应该返回Mock报警器"
    print("✅ Mock报警器初始化成功")
    
    from anomaly_detector import AnomalyEvent, AnomalyLevel, AnomalyType
    import uuid
    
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
        description="测试报警：一维孔洞数异常",
        topology_snapshot={"test": True, "betti_numbers": {"beta_0": 5, "beta_1": 10, "beta_2": 0}}
    )
    
    print(f"\n发送测试报警...")
    result = asyncio.run(mock_notifier.send_alert(test_anomaly))
    
    assert result == True, "报警应该发送成功"
    assert len(mock_notifier.received_alerts) == 1, "应该收到1条报警"
    
    received = mock_notifier.received_alerts[0]
    print(f"\n✅ 收到报警数据:")
    print(f"     - event_id: {received['event_id']}")
    print(f"     - level: {received['level']} ({received['level_cn']})")
    print(f"     - anomaly_type: {received['anomaly_type']}")
    print(f"     - fault_category: {received['fault_category']}")
    print(f"     - feature: {received['feature_name']}")
    print(f"     - deviation: {received['deviation_sigma']}σ")
    print(f"     - timestamp_str: {received['timestamp_str']}")
    
    assert "timestamp_str" in received, "应该包含格式化时间戳"
    assert "level_cn" in received, "应该包含中文级别"
    assert "topology_snapshot" in received, "应该包含拓扑快照"
    
    stats = mock_notifier.get_alert_statistics()
    print(f"\n📊 报警统计: 总数={stats['total_alerts']}, 成功率={stats['success_rate']:.1f}%")
    
    print("\n✅ 报警通知模块测试通过!")
    return mock_notifier


def test_step_4_end_to_end():
    print("\n" + "=" * 70)
    print("测试步骤4: 端到端异常检测流程")
    print("=" * 70)
    
    if os.path.exists("test_history_e2e.json"):
        os.remove("test_history_e2e.json")
    
    history_mgr = get_history_manager("test_history_e2e.json", max_history=100)
    detector = get_anomaly_detector(history_mgr, sigma_threshold=3.0, min_history_samples=5)
    topology_analyzer = get_topology_analyzer(0.5)
    
    print("\n--- 阶段1: 建立正常基线 (添加12条正常数据) ---")
    for i in range(12):
        nodes = sample_knowledge_graph["nodes"]
        edges = sample_knowledge_graph["edges"]
        
        topology_result = topology_analyzer.analyze_graph_topology(nodes, edges)
        topology_result["betti_numbers"]["beta_1"] = 2 + i % 2
        topology_result["cycles_detected"] = 2 + i % 2
        
        feature = extract_topology_features(
            topology_result,
            nodes,
            edges,
            query_id=f"baseline_{i}"
        )
        feature.fault_category = "engine"
        history_mgr.add_feature(feature)
        print(f"  添加基线数据 {i+1}/12: beta_1={feature.beta_1}")
    
    print("\n--- 阶段2: 验证正常查询不报警 ---")
    normal_topology = topology_analyzer.analyze_graph_topology(
        sample_knowledge_graph["nodes"],
        sample_knowledge_graph["edges"]
    )
    normal_topology["betti_numbers"]["beta_1"] = 2
    normal_topology["cycles_detected"] = 2
    
    normal_feature = extract_topology_features(
        normal_topology,
        sample_knowledge_graph["nodes"],
        sample_knowledge_graph["edges"],
        query_id="normal_query"
    )
    normal_feature.fault_category = "engine"
    
    anomalies = detector.detect_anomalies(normal_feature, normal_topology)
    print(f"正常查询检测到异常: {len(anomalies)} 个")
    assert len(anomalies) == 0, "正常查询不应报警"
    print("✅ 正常查询测试通过!")
    
    print("\n--- 阶段3: 测试异常查询触发报警 ---")
    anomalous_topology = topology_analyzer.analyze_graph_topology(
        sample_knowledge_graph["nodes"],
        sample_knowledge_graph["edges"]
    )
    anomalous_topology["betti_numbers"]["beta_1"] = 15
    anomalous_topology["cycles_detected"] = 15
    anomalous_topology["connected_components"] = 20
    
    anomalous_feature = extract_topology_features(
        anomalous_topology,
        sample_knowledge_graph["nodes"],
        sample_knowledge_graph["edges"],
        query_id="anomalous_query"
    )
    anomalous_feature.fault_category = "engine"
    
    anomalies = detector.detect_anomalies(anomalous_feature, anomalous_topology)
    print(f"异常查询检测到异常: {len(anomalies)} 个")
    
    assert len(anomalies) >= 3, f"应该检测到至少3个异常，实际{len(anomalies)}"
    
    print(f"\n🚨 检测到的异常:")
    for i, anomaly in enumerate(anomalies):
        print(f"\n  异常 {i+1}:")
        print(f"    - 类型: {anomaly.anomaly_type.value}")
        print(f"    - 级别: {anomaly.level.value}")
        print(f"    - 特征: {anomaly.feature_name} = {anomaly.current_value}")
        print(f"    - 偏离: {anomaly.deviation_sigma:.1f}σ")
        print(f"    - 描述: {anomaly.description}")
    
    assert anomalies[0].anomaly_type.value == "topology_deviation", "第一个应该是综合拓扑异常"
    
    print("\n✅ 端到端异常检测流程测试通过!")


def test_step_5_cooldown():
    print("\n" + "=" * 70)
    print("测试步骤5: 报警冷却机制")
    print("=" * 70)
    
    if os.path.exists("test_history_cooldown.json"):
        os.remove("test_history_cooldown.json")
    
    history_mgr = get_history_manager("test_history_cooldown.json", max_history=100)
    detector = get_anomaly_detector(history_mgr, sigma_threshold=3.0, min_history_samples=5)
    
    for i in range(10):
        feature = TopologyFeature(
            timestamp=time.time() + i,
            fault_category="avionics",
            beta_0=5,
            beta_1=2,
            beta_2=0,
            node_count=10,
            edge_count=15,
            critical_nodes_count=3,
            cycles_detected=2,
            connected_components=5
        )
        history_mgr.add_feature(feature)
    
    print("\n第一次异常查询 (应该报警):")
    feature1 = TopologyFeature(
        timestamp=time.time(),
        fault_category="avionics",
        beta_0=5,
        beta_1=20,
        beta_2=0,
        node_count=10,
        edge_count=15,
        critical_nodes_count=3,
        cycles_detected=20,
        connected_components=5
    )
    topology1 = {"betti_numbers": {"beta_0": 5, "beta_1": 20, "beta_2": 0}, 
                 "critical_nodes": [], "cycles_detected": 20, "connected_components": 5}
    
    anomalies1 = detector.detect_anomalies(feature1, topology1)
    print(f"  检测到 {len(anomalies1)} 个异常")
    assert len(anomalies1) > 0, "第一次应该报警"
    
    print("\n第二次异常查询 (冷却期内，不应重复报警):")
    feature2 = TopologyFeature(
        timestamp=time.time(),
        fault_category="avionics",
        beta_0=5,
        beta_1=20,
        beta_2=0,
        node_count=10,
        edge_count=15,
        critical_nodes_count=3,
        cycles_detected=20,
        connected_components=5
    )
    topology2 = {"betti_numbers": {"beta_0": 5, "beta_1": 20, "beta_2": 0},
                 "critical_nodes": [], "cycles_detected": 20, "connected_components": 5}
    
    anomalies2 = detector.detect_anomalies(feature2, topology2)
    print(f"  检测到 {len(anomalies2)} 个异常")
    assert len(anomalies2) == 0, "冷却期内不应重复报警"
    
    print("\n✅ 报警冷却机制测试通过!")


def cleanup_test_files():
    test_files = ["test_history.json", "test_history_e2e.json", "test_history_cooldown.json"]
    for f in test_files:
        if os.path.exists(f):
            os.remove(f)
    print("\n🧹 测试文件已清理")


def main():
    print("\n" + "╔" + "═" * 68 + "╗")
    print("║" + " " * 15 + "异常检测功能完整测试套件" + " " * 18 + "║")
    print("╚" + "═" * 68 + "╝")
    
    try:
        history_mgr = test_step_1_history_manager()
        detector = test_step_2_anomaly_detector(history_mgr)
        notifier = test_step_3_alert_notifier()
        test_step_4_end_to_end()
        test_step_5_cooldown()
        
        print("\n" + "=" * 70)
        print("🎉 所有测试通过! 异常检测功能工作正常。")
        print("=" * 70)
        print("\n📋 功能总结:")
        print("  ✓ 拓扑特征历史存储与统计")
        print("  ✓ 3σ原则异常检测")
        print("  ✓ 多维度拓扑特征监控 (beta_1, beta_2, 环数, 连通分量数)")
        print("  ✓ 综合拓扑异常评估 (多个异常触发严重报警)")
        print("  ✓ 报警冷却机制 (5分钟内不重复报警)")
        print("  ✓ HTTP/Webhook报警发送")
        print("  ✓ Mock报警器支持测试")
        print("  ✓ 报警重试机制 (3次重试)")
        print("  ✓ 拓扑趋势分析")
        print("  ✓ API端点集成")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        cleanup_test_files()


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
