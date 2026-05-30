import sys
import json

from config import settings
from nlp_module import get_keyword_extractor
from topology_analyzer import get_topology_analyzer
from sample_data import get_sample_subgraph


def test_keyword_extraction():
    print("=" * 60)
    print("测试1: 自然语言关键词提取")
    print("=" * 60)
    
    extractor = get_keyword_extractor(settings.AVIATION_KEYWORDS)
    
    test_texts = [
        "发动机风扇出现异常振动，疑似叶片损坏导致",
        "液压系统警告灯亮起，压力不足，可能是阀门堵塞",
        "起落架收放异常，轮胎气压低，刹车片磨损严重",
        "航电系统报错，传感器失效，计算机故障"
    ]
    
    for text in test_texts:
        print(f"\n输入文本: {text}")
        keywords = extractor.extract_keywords(text, top_k=8)
        print("提取关键词:")
        for kw in keywords:
            domain_flag = "✓" if kw["is_domain"] else " "
            print(f"  {domain_flag} [{kw['category']:12}] {kw['keyword']:10} - 权重: {kw['weight']:.4f}")
    
    return True


def test_topology_analysis():
    print("\n" + "=" * 60)
    print("测试2: 拓扑数据分析（持久同调）")
    print("=" * 60)
    
    analyzer = get_topology_analyzer(settings.PERSISTENCE_THRESHOLD)
    
    subgraph = get_sample_subgraph(["发动机", "振动", "故障"])
    
    print(f"\n子图节点数: {len(subgraph['nodes'])}")
    print(f"子图边数: {len(subgraph['edges'])}")
    
    result = analyzer.analyze_graph_topology(subgraph["nodes"], subgraph["edges"])
    
    print("\nBetti数:")
    for dim, value in result["betti_numbers"].items():
        print(f"  {dim}: {value}")
    
    print(f"\n连通分量数: {result['connected_components']}")
    print(f"检测到环数: {result['cycles_detected']}")
    
    print("\n持久同调显著特征:")
    for p in result["persistence_diagram"][:5]:
        sig = "★" if p["significant"] else " "
        print(f"  {sig} 维度{p['dimension']}: 诞生={p['birth']:.4f}, 死亡={p['death']:.4f}, 持久度={p['persistence']:.4f}")
    
    print("\n关键节点排名:")
    for node in result["critical_nodes"][:5]:
        critical = "⚡" if node["is_critical"] else " "
        print(f"  {critical} {node['node_id']:30} - 分数: {node['score']:.4f}")
    
    return True


def test_key_path_finding():
    print("\n" + "=" * 60)
    print("测试3: 关键链路查找")
    print("=" * 60)
    
    analyzer = get_topology_analyzer(settings.PERSISTENCE_THRESHOLD)
    subgraph = get_sample_subgraph(["发动机", "故障", "维修"])
    
    start_nodes = ["fan_blade_damage", "bird_strike"]
    end_nodes = ["engine_fan_vibration", "blade_replacement"]
    
    print(f"\n起始节点: {start_nodes}")
    print(f"目标节点: {end_nodes}")
    
    paths = analyzer.find_key_paths(
        subgraph["nodes"],
        subgraph["edges"],
        start_nodes=start_nodes,
        end_nodes=end_nodes,
        max_path_length=4
    )
    
    print(f"\n找到 {len(paths)} 条关键路径:")
    for i, path in enumerate(paths[:5], 1):
        print(f"\n  路径{i} (长度={path['length']}, 平均权重={path['avg_weight']:.4f}):")
        for j, node_id in enumerate(path["path"]):
            node = next((n for n in subgraph["nodes"] if n["id"] == node_id), None)
            name = node["name"] if node else node_id
            prefix = "  → " if j > 0 else "    "
            print(f"  {prefix}{name}")
        
        print("    关系链:")
        for edge in path["edges"]:
            source = next((n["name"] for n in subgraph["nodes"] if n["id"] == edge["source"]), edge["source"])
            target = next((n["name"] for n in subgraph["nodes"] if n["id"] == edge["target"]), edge["target"])
            print(f"      {source} --[{edge['relation']}]--> {target}")
    
    return True


def test_end_to_end():
    print("\n" + "=" * 60)
    print("测试4: 端到端模拟流程")
    print("=" * 60)
    
    user_query = "发动机风扇振动很大，可能有叶片损坏需要维修"
    print(f"\n用户查询: {user_query}")
    
    extractor = get_keyword_extractor(settings.AVIATION_KEYWORDS)
    analyzer = get_topology_analyzer(settings.PERSISTENCE_THRESHOLD)
    
    print("\n[步骤1] 关键词提取...")
    keywords = extractor.extract_keywords(user_query, top_k=10)
    keyword_list = [k["keyword"] for k in keywords]
    print(f"  提取到 {len(keywords)} 个关键词: {', '.join(keyword_list[:6])}...")
    
    print("\n[步骤2] 知识图谱检索...")
    subgraph = get_sample_subgraph(keyword_list)
    print(f"  找到 {len(subgraph['nodes'])} 个节点, {len(subgraph['edges'])} 条边")
    
    print("\n[步骤3] 拓扑数据分析...")
    topology_result = analyzer.analyze_graph_topology(
        subgraph["nodes"],
        subgraph["edges"]
    )
    critical_nodes = [n["node_id"] for n in topology_result["critical_nodes"] if n["is_critical"]]
    print(f"  发现 {len(critical_nodes)} 个关键节点")
    print(f"  检测到 {topology_result['cycles_detected']} 个环路结构")
    
    print("\n[步骤4] 关键故障链路分析...")
    fault_paths = analyzer.find_key_paths(
        subgraph["nodes"],
        subgraph["edges"],
        start_nodes=[critical_nodes[0]] if critical_nodes else [],
        end_nodes=critical_nodes[1:3] if len(critical_nodes) > 1 else [],
        max_path_length=5
    )
    print(f"  找到 {len(fault_paths)} 条潜在故障传播路径")
    
    print("\n" + "-" * 60)
    print("分析结果摘要:")
    print("-" * 60)
    
    print("\n1. 主要故障关键词:")
    for kw in keywords[:5]:
        print(f"   • {kw['keyword']} ({kw['category']})")
    
    print("\n2. 关键故障节点:")
    for n in topology_result["critical_nodes"][:3]:
        node = next((item for item in subgraph["nodes"] if item["id"] == n["node_id"]), None)
        name = node["name"] if node else n["node_id"]
        print(f"   • {name} - 重要性分数: {n['score']:.4f}")
    
    print("\n3. 推荐维修建议:")
    print("   • 进行风扇叶片外观检查，确认是否存在损伤")
    print("   • 执行发动机振动测试，分析振动频谱")
    print("   • 检查叶片动平衡状态")
    print("   • 如确认叶片损坏，建议更换受损叶片")
    
    return True


def main():
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 15 + "航空维修知识图谱查询系统" + " " * 17 + "║")
    print("║" + " " * 18 + "功能测试套件" + " " * 23 + "║")
    print("╚" + "═" * 58 + "╝")
    
    tests = [
        ("自然语言关键词提取", test_keyword_extraction),
        ("拓扑数据分析", test_topology_analysis),
        ("关键链路查找", test_key_path_finding),
        ("端到端模拟流程", test_end_to_end)
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            print(f"\n❌ 测试 '{name}' 失败: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"测试完成: {passed} 通过, {failed} 失败")
    print("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
