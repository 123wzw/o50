import time
import sys
from topology_analyzer import get_topology_analyzer
from sample_data import sample_knowledge_graph


def test_case_1_isolated_nodes_mixed():
    """测试用例1: 混合孤立节点和连接节点"""
    print("\n" + "=" * 70)
    print("测试用例1: 混合孤立节点和连接节点的维修记录子图")
    print("=" * 70)
    
    analyzer = get_topology_analyzer(0.5)
    
    nodes = [
        {"id": "node_1", "name": "维修记录A", "label": "Maintenance"},
        {"id": "node_2", "name": "维修记录B", "label": "Maintenance"},
        {"id": "node_3", "name": "孤立节点1", "label": "Component"},
        {"id": "node_4", "name": "孤立节点2", "label": "Component"},
        {"id": "node_5", "name": "孤立节点3", "label": "Component"},
        {"id": "node_6", "name": "孤立节点4", "label": "Symptom"},
        {"id": "node_7", "name": "孤立节点5", "label": "Fault"},
        {"id": "node_8", "name": "孤立节点6", "label": "Maintenance"},
        {"id": "node_9", "name": "孤立节点7", "label": "Component"},
        {"id": "node_10", "name": "孤立节点8", "label": "Component"},
    ]
    
    edges = [
        {"source": "node_1", "target": "node_2", "relation": "RELATED_TO", "weight": 0.8}
    ]
    
    print(f"节点数: {len(nodes)}, 边数: {len(edges)}")
    print(f"孤立节点数: {len(nodes) - 2}")
    
    start_time = time.time()
    result = analyzer.analyze_graph_topology(nodes, edges)
    elapsed = time.time() - start_time
    
    print(f"\n⏱️  计算耗时: {elapsed:.4f} 秒")
    
    assert elapsed < 1.0, f"计算时间过长: {elapsed:.4f}秒 (应该<1秒)"
    assert "isolated_nodes" in result, "结果应包含isolated_nodes字段"
    assert len(result["isolated_nodes"]) == 8, f"应该有8个孤立节点，实际{len(result['isolated_nodes'])}"
    assert result["connected_nodes_count"] == 2, f"应该有2个连接节点"
    assert result["betti_numbers"]["beta_0"] >= 8, f"连通分量应该>=8，实际{result['betti_numbers']['beta_0']}"
    
    print(f"✅ 通过! 孤立节点: {result['isolated_nodes']}")
    print(f"✅ 连通分量数: {result['connected_components']}")
    return True


def test_case_2_all_isolated():
    """测试用例2: 全部为孤立节点"""
    print("\n" + "=" * 70)
    print("测试用例2: 全部为孤立节点（无边图）")
    print("=" * 70)
    
    analyzer = get_topology_analyzer(0.5)
    
    nodes = []
    for i in range(20):
        nodes.append({
            "id": f"isolated_{i}",
            "name": f"孤立维修记录{i}",
            "label": "Maintenance"
        })
    
    edges = []
    
    print(f"节点数: {len(nodes)}, 边数: {len(edges)}")
    
    start_time = time.time()
    result = analyzer.analyze_graph_topology(nodes, edges)
    elapsed = time.time() - start_time
    
    print(f"\n⏱️  计算耗时: {elapsed:.4f} 秒")
    
    assert elapsed < 0.5, f"计算时间过长: {elapsed:.4f}秒 (应该<0.5秒)"
    assert result["betti_numbers"]["beta_0"] == 20, f"Betti_0应该是20，实际{result['betti_numbers']['beta_0']}"
    assert result["betti_numbers"]["beta_1"] == 0, f"Betti_1应该是0"
    assert result["cycles_detected"] == 0, f"环数应该是0"
    assert result["connected_nodes_count"] == 0, f"连接节点数应该是0"
    assert "note" in result, "应该有说明字段"
    
    print(f"✅ 通过! 连通分量数: {result['connected_components']}")
    print(f"✅ 说明: {result.get('note', 'N/A')}")
    return True


def test_case_3_normal_graph():
    """测试用例3: 正常知识图谱（确保原有功能正常）"""
    print("\n" + "=" * 70)
    print("测试用例3: 正常航空维修知识图谱")
    print("=" * 70)
    
    analyzer = get_topology_analyzer(0.5)
    
    nodes = sample_knowledge_graph["nodes"]
    edges = sample_knowledge_graph["edges"]
    
    print(f"节点数: {len(nodes)}, 边数: {len(edges)}")
    
    start_time = time.time()
    result = analyzer.analyze_graph_topology(nodes, edges)
    elapsed = time.time() - start_time
    
    print(f"\n⏱️  计算耗时: {elapsed:.4f} 秒")
    
    assert elapsed < 2.0, f"计算时间过长: {elapsed:.4f}秒"
    assert "betti_numbers" in result
    assert "critical_nodes" in result
    assert len(result["critical_nodes"]) == len(nodes)
    
    critical_nodes = [n for n in result["critical_nodes"] if n["is_critical"]]
    print(f"✅ 通过! 关键节点数: {len(critical_nodes)}")
    print(f"✅ Betti数: {result['betti_numbers']}")
    
    if len(critical_nodes) > 0:
        print(f"✅ Top 3关键节点:")
        for n in result["critical_nodes"][:3]:
            node = next((item for item in nodes if item["id"] == n["node_id"]), None)
            name = node["name"] if node else n["node_id"]
            print(f"   - {name}: {n['score']:.4f}")
    
    return True


def test_case_4_single_node():
    """测试用例4: 单个节点"""
    print("\n" + "=" * 70)
    print("测试用例4: 单个节点（边界情况）")
    print("=" * 70)
    
    analyzer = get_topology_analyzer(0.5)
    
    nodes = [{"id": "single", "name": "单独维修记录", "label": "Maintenance"}]
    edges = []
    
    print(f"节点数: {len(nodes)}, 边数: {len(edges)}")
    
    start_time = time.time()
    result = analyzer.analyze_graph_topology(nodes, edges)
    elapsed = time.time() - start_time
    
    print(f"\n⏱️  计算耗时: {elapsed:.4f} 秒")
    
    assert elapsed < 0.1, f"计算时间过长: {elapsed:.4f}秒"
    assert result["betti_numbers"]["beta_0"] == 1
    assert len(result["critical_nodes"]) == 1
    
    print(f"✅ 通过! 连通分量: {result['connected_components']}")
    return True


def test_case_5_empty_graph():
    """测试用例5: 空图"""
    print("\n" + "=" * 70)
    print("测试用例5: 空图（边界情况）")
    print("=" * 70)
    
    analyzer = get_topology_analyzer(0.5)
    
    nodes = []
    edges = []
    
    print(f"节点数: {len(nodes)}, 边数: {len(edges)}")
    
    start_time = time.time()
    result = analyzer.analyze_graph_topology(nodes, edges)
    elapsed = time.time() - start_time
    
    print(f"\n⏱️  计算耗时: {elapsed:.4f} 秒")
    
    assert elapsed < 0.1, f"计算时间过长: {elapsed:.4f}秒"
    assert result["betti_numbers"]["beta_0"] == 0
    assert len(result["critical_nodes"]) == 0
    
    print(f"✅ 通过! 返回空结果")
    return True


def test_case_6_large_graph_fallback():
    """测试用例6: 大规模图触发备用分析方法"""
    print("\n" + "=" * 70)
    print("测试用例6: 大规模图（>30节点触发NetworkX备用方法）")
    print("=" * 70)
    
    analyzer = get_topology_analyzer(0.5)
    
    nodes = []
    edges = []
    
    for i in range(50):
        nodes.append({
            "id": f"node_{i}",
            "name": f"节点{i}",
            "label": "Component"
        })
    
    for i in range(40):
        edges.append({
            "source": f"node_{i}",
            "target": f"node_{i+1}",
            "relation": "RELATED_TO",
            "weight": 0.5 + (i % 5) * 0.1
        })
    
    print(f"节点数: {len(nodes)}, 边数: {len(edges)}")
    
    start_time = time.time()
    result = analyzer.analyze_graph_topology(nodes, edges)
    elapsed = time.time() - start_time
    
    print(f"\n⏱️  计算耗时: {elapsed:.4f} 秒")
    
    assert elapsed < 3.0, f"计算时间过长: {elapsed:.4f}秒 (应该<3秒)"
    assert "note" in result, "应该有说明字段"
    assert "NetworkX" in result.get("note", ""), "应该说明使用了NetworkX"
    
    print(f"✅ 通过! {result.get('note', '')}")
    print(f"✅ 连通分量: {result['connected_components']}, 环数: {result['cycles_detected']}")
    return True


def test_case_7_two_nodes_one_edge():
    """测试用例7: 两个节点一条边"""
    print("\n" + "=" * 70)
    print("测试用例7: 最小连接图 - 两个节点一条边")
    print("=" * 70)
    
    analyzer = get_topology_analyzer(0.5)
    
    nodes = [
        {"id": "fault_1", "name": "发动机振动", "label": "Symptom"},
        {"id": "fault_2", "name": "叶片损坏", "label": "Fault"}
    ]
    edges = [
        {"source": "fault_2", "target": "fault_1", "relation": "CAUSES", "weight": 0.9}
    ]
    
    print(f"节点数: {len(nodes)}, 边数: {len(edges)}")
    
    start_time = time.time()
    result = analyzer.analyze_graph_topology(nodes, edges)
    elapsed = time.time() - start_time
    
    print(f"\n⏱️  计算耗时: {elapsed:.4f} 秒")
    
    assert elapsed < 0.5, f"计算时间过长: {elapsed:.4f}秒"
    assert result["betti_numbers"]["beta_0"] == 1, f"应该是1个连通分量"
    assert result["connected_nodes_count"] == 2, f"应该有2个连接节点"
    assert len(result["isolated_nodes"]) == 0, f"不应该有孤立节点"
    
    print(f"✅ 通过! 连通分量: {result['connected_components']}")
    return True


def main():
    print("\n" + "╔" + "═" * 68 + "╗")
    print("║" + " " * 10 + "持久同调模块死循环问题修复验证测试" + " " * 15 + "║")
    print("╚" + "═" * 68 + "╝")
    
    tests = [
        ("混合孤立节点图", test_case_1_isolated_nodes_mixed),
        ("全孤立节点图", test_case_2_all_isolated),
        ("正常知识图谱", test_case_3_normal_graph),
        ("单个节点", test_case_4_single_node),
        ("空图", test_case_5_empty_graph),
        ("大规模图备用方法", test_case_6_large_graph_fallback),
        ("两节点一边", test_case_7_two_nodes_one_edge),
    ]
    
    passed = 0
    failed = 0
    failures = []
    
    for name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                failed += 1
                failures.append(name)
        except Exception as e:
            print(f"\n❌ 测试 '{name}' 失败: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
            failures.append(name)
    
    print("\n" + "=" * 70)
    print(f"测试结果: {passed} 通过, {failed} 失败")
    print("=" * 70)
    
    if failures:
        print(f"\n❌ 失败的测试: {', '.join(failures)}")
        return False
    else:
        print("\n🎉 所有测试通过! 死循环问题已修复。")
        print("\n📊 修复要点:")
        print("  1. 孤立节点预分类，避免Floyd-Warshall无效计算")
        print("  2. 优化三重循环，只对连接节点计算最短路径")
        print("  3. 增加max_dist边界检查，防止全零距离矩阵")
        print("  4. 无边图快速返回，避免进入GUDHI计算")
        print("  5. 大规模图(>30节点)使用NetworkX备用方法")
        print("  6. GUDHI异常捕获，增加容错性")
        print("  7. 介数中心性计算增加超时和采样优化")
        return True


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
