import time
import signal

from topology_analyzer import get_topology_analyzer


def timeout_handler(signum, frame):
    raise TimeoutError("计算超时！可能陷入死循环")


def test_isolated_nodes():
    print("=" * 60)
    print("测试: 包含孤立节点的维修记录子图")
    print("=" * 60)
    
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
    
    print(f"\n节点数: {len(nodes)} (其中孤立节点: {len(nodes) - 2})")
    print(f"边数: {len(edges)}")
    print("\n节点列表:")
    for node in nodes:
        print(f"  - {node['name']} ({node['id']})")
    
    print("\n开始计算拓扑分析...")
    print("(如果超过5秒未完成，说明存在死循环问题)")
    
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(5)
    
    try:
        start_time = time.time()
        result = analyzer.analyze_graph_topology(nodes, edges)
        elapsed = time.time() - start_time
        
        signal.alarm(0)
        
        print(f"\n✅ 计算完成，耗时: {elapsed:.4f} 秒")
        print(f"\nBetti数: {result['betti_numbers']}")
        print(f"连通分量: {result['connected_components']}")
        print(f"关键节点数: {len(result['critical_nodes'])}")
        
        return True
        
    except TimeoutError as e:
        print(f"\n❌ {e}")
        return False
    except Exception as e:
        signal.alarm(0)
        print(f"\n❌ 计算出错: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_large_isolated_graph():
    print("\n" + "=" * 60)
    print("测试: 大规模孤立节点图 (压力测试)")
    print("=" * 60)
    
    analyzer = get_topology_analyzer(0.5)
    
    nodes = []
    for i in range(50):
        nodes.append({
            "id": f"isolated_{i}",
            "name": f"孤立节点{i}",
            "label": "Component"
        })
    
    edges = []
    
    print(f"\n节点数: {len(nodes)} (全部为孤立节点)")
    print(f"边数: {len(edges)}")
    
    signal.signal(signal.SIGALRM, timeout_handler)
    signal.alarm(5)
    
    try:
        start_time = time.time()
        result = analyzer.analyze_graph_topology(nodes, edges)
        elapsed = time.time() - start_time
        
        signal.alarm(0)
        
        print(f"\n✅ 计算完成，耗时: {elapsed:.4f} 秒")
        print(f"\nBetti数: {result['betti_numbers']}")
        print(f"连通分量: {result['connected_components']}")
        
        return True
        
    except TimeoutError as e:
        print(f"\n❌ {e}")
        return False
    except Exception as e:
        signal.alarm(0)
        print(f"\n❌ 计算出错: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    import sys
    if sys.platform == 'win32':
        print("⚠️  Windows系统不支持SIGALRM，跳过超时检测")
        print("⚠️  手动观察运行时间，如果超过5秒请按Ctrl+C终止")
        print()
    
    test1_passed = test_isolated_nodes()
    test2_passed = test_large_isolated_graph()
    
    print("\n" + "=" * 60)
    if test1_passed and test2_passed:
        print("✅ 所有测试通过")
    else:
        print("❌ 存在问题，需要修复")
    print("=" * 60)
