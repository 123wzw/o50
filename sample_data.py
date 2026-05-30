sample_knowledge_graph = {
    "nodes": [
        {
            "id": "engine_fan_vibration",
            "name": "发动机风扇振动",
            "label": "Symptom",
            "description": "发动机风扇出现异常振动现象",
            "severity": "high"
        },
        {
            "id": "fan_blade_damage",
            "name": "风扇叶片损坏",
            "label": "Fault",
            "description": "风扇叶片出现磨损或裂纹",
            "category": "engine"
        },
        {
            "id": "blade_balance_issue",
            "name": "叶片动平衡失效",
            "label": "Fault",
            "description": "风扇叶片动平衡超出允许范围",
            "category": "engine"
        },
        {
            "id": "bird_strike",
            "name": "鸟击",
            "label": "Cause",
            "description": "飞行过程中遭遇鸟群撞击",
            "category": "external"
        },
        {
            "id": "foreign_object_damage",
            "name": "异物损伤",
            "label": "Fault",
            "description": "外来物体造成的部件损伤",
            "category": "engine"
        },
        {
            "id": "engine_oil_leak",
            "name": "发动机漏油",
            "label": "Symptom",
            "description": "发动机润滑油泄漏现象",
            "severity": "medium"
        },
        {
            "id": "seal_failure",
            "name": "密封件失效",
            "label": "Fault",
            "description": "油封或密封圈老化破损",
            "category": "engine"
        },
        {
            "id": "oil_pump_fault",
            "name": "油泵故障",
            "label": "Fault",
            "description": "润滑油泵工作异常",
            "category": "hydraulic"
        },
        {
            "id": "hydraulic_system_warning",
            "name": "液压系统警告",
            "label": "Symptom",
            "description": "液压系统出现压力异常警告",
            "severity": "high"
        },
        {
            "id": "hydraulic_pump_failure",
            "name": "液压泵故障",
            "label": "Fault",
            "description": "液压主泵输出压力不足",
            "category": "hydraulic"
        },
        {
            "id": "valve_blockage",
            "name": "阀门堵塞",
            "label": "Fault",
            "description": "液压阀被杂质堵塞",
            "category": "hydraulic"
        },
        {
            "id": "landing_gear_issue",
            "name": "起落架异常",
            "label": "Symptom",
            "description": "起落架收放过程出现异常",
            "severity": "high"
        },
        {
            "id": "brake_wear",
            "name": "刹车片磨损",
            "label": "Fault",
            "description": "刹车装置磨损超标",
            "category": "landing_gear"
        },
        {
            "id": "tire_pressure_low",
            "name": "轮胎气压低",
            "label": "Fault",
            "description": "起落架轮胎气压不足",
            "category": "landing_gear"
        },
        {
            "id": "avionics_error",
            "name": "航电系统错误",
            "label": "Symptom",
            "description": "航空电子系统报错",
            "severity": "medium"
        },
        {
            "id": "sensor_failure",
            "name": "传感器失效",
            "label": "Fault",
            "description": "关键传感器信号异常",
            "category": "avionics"
        },
        {
            "id": "computer_fault",
            "name": "计算机故障",
            "label": "Fault",
            "description": "飞行控制计算机异常",
            "category": "avionics"
        },
        {
            "id": "fan_blade_inspection",
            "name": "风扇叶片检查",
            "label": "Maintenance",
            "description": "目视检查风扇叶片损伤情况",
            "duration": "2h"
        },
        {
            "id": "vibration_test",
            "name": "振动测试",
            "label": "Maintenance",
            "description": "进行发动机振动频谱分析",
            "duration": "1h"
        },
        {
            "id": "blade_replacement",
            "name": "叶片更换",
            "label": "Maintenance",
            "description": "更换损坏的风扇叶片",
            "duration": "8h"
        }
    ],
    "edges": [
        {
            "source": "fan_blade_damage",
            "target": "engine_fan_vibration",
            "relation": "CAUSES",
            "weight": 0.9
        },
        {
            "source": "blade_balance_issue",
            "target": "engine_fan_vibration",
            "relation": "CAUSES",
            "weight": 0.85
        },
        {
            "source": "bird_strike",
            "target": "fan_blade_damage",
            "relation": "CAUSES",
            "weight": 0.8
        },
        {
            "source": "bird_strike",
            "target": "foreign_object_damage",
            "relation": "LEADS_TO",
            "weight": 0.75
        },
        {
            "source": "foreign_object_damage",
            "target": "fan_blade_damage",
            "relation": "RELATED_TO",
            "weight": 0.7
        },
        {
            "source": "seal_failure",
            "target": "engine_oil_leak",
            "relation": "CAUSES",
            "weight": 0.9
        },
        {
            "source": "oil_pump_fault",
            "target": "engine_oil_leak",
            "relation": "CAUSES",
            "weight": 0.7
        },
        {
            "source": "hydraulic_pump_failure",
            "target": "hydraulic_system_warning",
            "relation": "CAUSES",
            "weight": 0.95
        },
        {
            "source": "valve_blockage",
            "target": "hydraulic_system_warning",
            "relation": "CAUSES",
            "weight": 0.8
        },
        {
            "source": "brake_wear",
            "target": "landing_gear_issue",
            "relation": "CAUSES",
            "weight": 0.7
        },
        {
            "source": "tire_pressure_low",
            "target": "landing_gear_issue",
            "relation": "CAUSES",
            "weight": 0.75
        },
        {
            "source": "sensor_failure",
            "target": "avionics_error",
            "relation": "CAUSES",
            "weight": 0.9
        },
        {
            "source": "computer_fault",
            "target": "avionics_error",
            "relation": "CAUSES",
            "weight": 0.85
        },
        {
            "source": "engine_fan_vibration",
            "target": "fan_blade_inspection",
            "relation": "REQUIRES",
            "weight": 0.8
        },
        {
            "source": "engine_fan_vibration",
            "target": "vibration_test",
            "relation": "REQUIRES",
            "weight": 0.9
        },
        {
            "source": "fan_blade_damage",
            "target": "blade_replacement",
            "relation": "REQUIRES",
            "weight": 0.95
        },
        {
            "source": "engine_oil_leak",
            "target": "hydraulic_system_warning",
            "relation": "RELATED_TO",
            "weight": 0.4
        },
        {
            "source": "oil_pump_fault",
            "target": "hydraulic_pump_failure",
            "relation": "RELATED_TO",
            "weight": 0.5
        }
    ]
}


def get_sample_subgraph(keywords=None):
    if keywords is None:
        return sample_knowledge_graph
    
    matched_node_ids = set()
    for node in sample_knowledge_graph["nodes"]:
        for keyword in keywords:
            if (keyword in node.get("name", "") or 
                keyword in node.get("description", "") or
                keyword in node.get("category", "")):
                matched_node_ids.add(node["id"])
                break
    
    if not matched_node_ids:
        return {"nodes": [], "edges": []}
    
    expanded_node_ids = set(matched_node_ids)
    matched_edges = []
    
    for edge in sample_knowledge_graph["edges"]:
        if edge["source"] in matched_node_ids or edge["target"] in matched_node_ids:
            matched_edges.append(edge)
            expanded_node_ids.add(edge["source"])
            expanded_node_ids.add(edge["target"])
    
    matched_nodes = [
        node for node in sample_knowledge_graph["nodes"]
        if node["id"] in expanded_node_ids
    ]
    
    return {"nodes": matched_nodes, "edges": matched_edges}


def print_graph_info(graph):
    print(f"节点数量: {len(graph['nodes'])}")
    print(f"边数量: {len(graph['edges'])}")
    print("\n节点列表:")
    for node in graph["nodes"]:
        print(f"  - [{node['label']}] {node['name']} ({node['id']})")
    print("\n边列表:")
    for edge in graph["edges"]:
        print(f"  - {edge['source']} {edge['relation']} {edge['target']}")


if __name__ == "__main__":
    print("航空维修知识图谱 - 示例数据")
    print("=" * 50)
    print_graph_info(sample_knowledge_graph)
    
    print("\n" + "=" * 50)
    print("搜索关键词 '发动机' 的子图:")
    subgraph = get_sample_subgraph(["发动机"])
    print_graph_info(subgraph)
