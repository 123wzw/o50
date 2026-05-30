import gudhi as gd
import numpy as np
import networkx as nx
from typing import List, Dict, Tuple, Set, Optional
from collections import defaultdict
import warnings
warnings.filterwarnings("ignore", category=RuntimeWarning)


class TopologyAnalyzer:
    def __init__(self, persistence_threshold: float = 0.5, max_nodes_for_rips: int = 30):
        self.persistence_threshold = persistence_threshold
        self.max_nodes_for_rips = max_nodes_for_rips
    
    def analyze_graph_topology(self, nodes: List[Dict], edges: List[Dict]) -> Dict:
        if len(nodes) == 0:
            return self._empty_result()
        
        if len(edges) == 0:
            return self._handle_edgeless_graph(nodes)
        
        node_index = {node["id"]: i for i, node in enumerate(nodes)}
        n = len(nodes)
        
        connected_nodes, isolated_nodes = self._classify_nodes(nodes, edges, node_index)
        
        if len(connected_nodes) == 0:
            return self._handle_edgeless_graph(nodes)
        
        if n > self.max_nodes_for_rips:
            return self._analyze_large_graph(nodes, edges, node_index, connected_nodes, isolated_nodes)
        
        distance_matrix = self._compute_distance_matrix_optimized(
            nodes, edges, node_index, connected_nodes
        )
        
        try:
            rips_complex = gd.RipsComplex(distance_matrix=distance_matrix, max_edge_length=10.0)
            simplex_tree = rips_complex.create_simplex_tree(max_dimension=2)
            
            persistence = simplex_tree.persistence()
            persistence_pairs = self._process_persistence(persistence)
            
            betti_numbers = simplex_tree.betti_numbers()
            
        except Exception as e:
            print(f"GUDHI计算异常，使用备用方法: {e}")
            betti_numbers = [len(connected_nodes) + len(isolated_nodes), 0, 0]
            persistence_pairs = []
        
        critical_nodes = self._identify_critical_nodes(nodes, edges, persistence_pairs, node_index)
        
        topological_features = {
            "betti_numbers": {
                "beta_0": betti_numbers[0] if len(betti_numbers) > 0 else len(connected_nodes) + len(isolated_nodes),
                "beta_1": betti_numbers[1] if len(betti_numbers) > 1 else 0,
                "beta_2": betti_numbers[2] if len(betti_numbers) > 2 else 0
            },
            "persistence_diagram": persistence_pairs,
            "critical_nodes": critical_nodes,
            "connected_components": betti_numbers[0] if len(betti_numbers) > 0 else len(connected_nodes) + len(isolated_nodes),
            "cycles_detected": betti_numbers[1] if len(betti_numbers) > 1 else 0,
            "isolated_nodes": [nodes[i]["id"] for i in isolated_nodes],
            "connected_nodes_count": len(connected_nodes)
        }
        
        return topological_features
    
    def _classify_nodes(self, nodes: List[Dict], edges: List[Dict], 
                         node_index: Dict[str, int]) -> Tuple[List[int], List[int]]:
        connected_indices = set()
        
        for edge in edges:
            source = edge.get("source")
            target = edge.get("target")
            if source in node_index:
                connected_indices.add(node_index[source])
            if target in node_index:
                connected_indices.add(node_index[target])
        
        all_indices = set(range(len(nodes)))
        isolated_indices = sorted(list(all_indices - connected_indices))
        connected_indices_sorted = sorted(list(connected_indices))
        
        return connected_indices_sorted, isolated_indices
    
    def _compute_distance_matrix_optimized(self, nodes: List[Dict], edges: List[Dict], 
                                            node_index: Dict[str, int],
                                            connected_indices: List[int]) -> np.ndarray:
        n = len(nodes)
        distance_matrix = np.full((n, n), np.inf)
        np.fill_diagonal(distance_matrix, 0.0)
        
        connected_set = set(connected_indices)
        
        for edge in edges:
            source = edge.get("source")
            target = edge.get("target")
            weight = edge.get("weight", 1.0)
            
            if source in node_index and target in node_index:
                i = node_index[source]
                j = node_index[target]
                dist = 1.0 / weight if weight > 0 else 1.0
                distance_matrix[i][j] = dist
                distance_matrix[j][i] = dist
        
        for k in connected_indices:
            for i in connected_indices:
                if i == k:
                    continue
                dik = distance_matrix[i][k]
                if dik == np.inf:
                    continue
                for j in connected_indices:
                    if j == k or j == i:
                        continue
                    dkj = distance_matrix[k][j]
                    if dkj == np.inf:
                        continue
                    new_dist = dik + dkj
                    if new_dist < distance_matrix[i][j]:
                        distance_matrix[i][j] = new_dist
        
        finite_values = distance_matrix[distance_matrix != np.inf]
        if len(finite_values) > 0:
            max_dist = np.max(finite_values)
            if max_dist == 0:
                max_dist = 1.0
        else:
            max_dist = 1.0
        
        for i in range(n):
            for j in range(n):
                if distance_matrix[i][j] == np.inf:
                    if i not in connected_set or j not in connected_set:
                        distance_matrix[i][j] = max_dist * 2
                    else:
                        distance_matrix[i][j] = max_dist * 1.5
        
        return distance_matrix
    
    def _handle_edgeless_graph(self, nodes: List[Dict]) -> Dict:
        critical_nodes = []
        for node in nodes:
            critical_nodes.append({
                "node_id": node["id"],
                "score": 0.1,
                "is_critical": False
            })
        
        return {
            "betti_numbers": {
                "beta_0": len(nodes),
                "beta_1": 0,
                "beta_2": 0
            },
            "persistence_diagram": [],
            "critical_nodes": critical_nodes,
            "connected_components": len(nodes),
            "cycles_detected": 0,
            "isolated_nodes": [node["id"] for node in nodes],
            "connected_nodes_count": 0,
            "note": "图中无边，所有节点均为孤立节点"
        }
    
    def _analyze_large_graph(self, nodes: List[Dict], edges: List[Dict],
                              node_index: Dict[str, int],
                              connected_indices: List[int],
                              isolated_indices: List[int]) -> Dict:
        G = nx.Graph()
        for node in nodes:
            G.add_node(node["id"])
        for edge in edges:
            G.add_edge(edge["source"], edge["target"], 
                       weight=edge.get("weight", 1.0))
        
        connected_components = list(nx.connected_components(G))
        num_components = len(connected_components)
        
        try:
            cycles = nx.cycle_basis(G)
            num_cycles = len(cycles)
        except:
            num_cycles = 0
        
        critical_nodes = self._identify_critical_nodes(nodes, edges, [], node_index)
        
        return {
            "betti_numbers": {
                "beta_0": num_components,
                "beta_1": num_cycles,
                "beta_2": 0
            },
            "persistence_diagram": [],
            "critical_nodes": critical_nodes,
            "connected_components": num_components,
            "cycles_detected": num_cycles,
            "isolated_nodes": [nodes[i]["id"] for i in isolated_indices],
            "connected_nodes_count": len(connected_indices),
            "note": "节点数量过多，使用NetworkX进行拓扑分析"
        }
    
    def _process_persistence(self, persistence: List[Tuple[int, Tuple[float, float]]]) -> List[Dict]:
        persistence_pairs = []
        
        for dim, (birth, death) in persistence:
            if death == float('inf'):
                continue
            
            persistence_value = death - birth
            
            if persistence_value >= self.persistence_threshold:
                persistence_pairs.append({
                    "dimension": dim,
                    "birth": round(birth, 4),
                    "death": round(death, 4),
                    "persistence": round(persistence_value, 4),
                    "significant": persistence_value > 1.0
                })
        
        persistence_pairs.sort(key=lambda x: x["persistence"], reverse=True)
        
        return persistence_pairs
    
    def _identify_critical_nodes(self, nodes: List[Dict], edges: List[Dict],
                                 persistence_pairs: List[Dict], 
                                 node_index: Dict[str, int]) -> List[Dict]:
        G = nx.Graph()
        
        for node in nodes:
            G.add_node(node["id"], **node)
        
        for edge in edges:
            G.add_edge(edge["source"], edge["target"], 
                       weight=edge.get("weight", 1.0))
        
        if len(nodes) <= 2 or len(edges) == 0:
            betweenness = {}
            closeness = {}
        elif len(nodes) > 50:
            betweenness = nx.betweenness_centrality(G, k=min(50, len(nodes)), weight="weight")
            closeness = {}
        else:
            try:
                betweenness = nx.betweenness_centrality(G, weight="weight", timeout=5)
            except:
                betweenness = {}
            try:
                closeness = nx.closeness_centrality(G)
            except:
                closeness = {}
        
        degree = dict(G.degree())
        max_degree = max(degree.values()) if degree and any(v > 0 for v in degree.values()) else 1
        
        significant_persistence = [p for p in persistence_pairs if p["significant"]]
        
        critical_scores = {}
        for node in nodes:
            node_id = node["id"]
            score = 0.0
            
            if node_id in betweenness:
                score += betweenness[node_id] * 0.4
            
            if node_id in closeness:
                score += closeness[node_id] * 0.3
            
            if node_id in degree and max_degree > 0:
                score += (degree[node_id] / max_degree) * 0.3
            
            score += len(significant_persistence) * 0.1
            
            critical_scores[node_id] = round(score, 4)
        
        ranked_nodes = sorted(
            [{"node_id": nid, "score": score, "is_critical": score > 0.3}
             for nid, score in critical_scores.items()],
            key=lambda x: x["score"],
            reverse=True
        )
        
        return ranked_nodes
    
    def find_key_paths(self, nodes: List[Dict], edges: List[Dict],
                       start_nodes: List[str], end_nodes: List[str],
                       max_path_length: int = 5) -> List[Dict]:
        if not start_nodes or not end_nodes:
            return []
        
        G = nx.DiGraph()
        
        for node in nodes:
            G.add_node(node["id"], **node)
        
        for edge in edges:
            G.add_edge(edge["source"], edge["target"],
                       weight=edge.get("weight", 1.0),
                       relation=edge.get("relation", "related_to"))
        
        all_paths = []
        
        for start in start_nodes:
            if start not in G.nodes():
                continue
            
            for end in end_nodes:
                if end not in G.nodes() or start == end:
                    continue
                
                try:
                    paths = list(nx.all_simple_paths(
                        G, source=start, target=end, cutoff=max_path_length
                    ))
                    
                    for path in paths:
                        path_edges = []
                        total_weight = 0.0
                        
                        for i in range(len(path) - 1):
                            edge_data = G.get_edge_data(path[i], path[i+1])
                            if edge_data:
                                path_edges.append({
                                    "source": path[i],
                                    "target": path[i+1],
                                    "relation": edge_data.get("relation"),
                                    "weight": edge_data.get("weight", 1.0)
                                })
                                total_weight += edge_data.get("weight", 1.0)
                        
                        all_paths.append({
                            "path": path,
                            "length": len(path),
                            "edges": path_edges,
                            "total_weight": round(total_weight, 4),
                            "avg_weight": round(total_weight / len(path_edges), 4) if path_edges else 0.0
                        })
                
                except (nx.NetworkXNoPath, nx.NodeNotFound):
                    continue
        
        all_paths.sort(key=lambda x: (x["length"], -x["avg_weight"]))
        
        return all_paths[:20]
    
    def compute_node_similarity(self, nodes: List[Dict], edges: List[Dict]) -> Dict[str, Dict[str, float]]:
        G = nx.Graph()
        
        for node in nodes:
            G.add_node(node["id"])
        
        for edge in edges:
            G.add_edge(edge["source"], edge["target"], 
                       weight=edge.get("weight", 1.0))
        
        similarity = defaultdict(dict)
        node_list = [n["id"] for n in nodes]
        
        for i, n1 in enumerate(node_list):
            for n2 in node_list[i+1:]:
                try:
                    sim = nx.adamic_adar_index(G, [(n1, n2)])
                    for _, _, score in sim:
                        similarity[n1][n2] = round(score, 4)
                        similarity[n2][n1] = round(score, 4)
                except:
                    pass
        
        return dict(similarity)
    
    def _empty_result(self) -> Dict:
        return {
            "betti_numbers": {"beta_0": 0, "beta_1": 0, "beta_2": 0},
            "persistence_diagram": [],
            "critical_nodes": [],
            "connected_components": 0,
            "cycles_detected": 0
        }


def get_topology_analyzer(threshold: float = 0.5) -> TopologyAnalyzer:
    return TopologyAnalyzer(threshold)
