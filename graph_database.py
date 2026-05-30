from neo4j import GraphDatabase, Driver, Session
from typing import List, Dict, Optional, Tuple
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class GraphDatabaseClient:
    def __init__(self, uri: str, user: str, password: str, database: str = "neo4j"):
        self.uri = uri
        self.user = user
        self.password = password
        self.database = database
        self.driver: Optional[Driver] = None
        self._connect()
    
    def _connect(self):
        try:
            self.driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password)
            )
            self.driver.verify_connectivity()
            logger.info("Successfully connected to Neo4j database")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            self.driver = None
    
    def close(self):
        if self.driver:
            self.driver.close()
            logger.info("Database connection closed")
    
    def is_connected(self) -> bool:
        return self.driver is not None
    
    def search_nodes_by_keywords(self, keywords: List[str], 
                                  node_labels: List[str] = None,
                                  limit: int = 50) -> List[Dict]:
        if not keywords:
            return []
        
        if not self.driver:
            logger.warning("Database not connected")
            return []
        
        if node_labels is None:
            node_labels = ["Component", "Fault", "Symptom", "Maintenance", "System"]
        
        results = []
        
        with self.driver.session(database=self.database) as session:
            for keyword in keywords:
                for label in node_labels:
                    query = f"""
                    MATCH (n:{label})
                    WHERE n.name CONTAINS $keyword 
                       OR n.description CONTAINS $keyword
                       OR n.id CONTAINS $keyword
                    RETURN n AS node, '{label}' AS label
                    LIMIT $limit
                    """
                    
                    try:
                        result = session.run(query, keyword=keyword, limit=limit)
                        for record in result:
                            node = dict(record["node"])
                            node["label"] = record["label"]
                            node["matched_keyword"] = keyword
                            if node not in results:
                                results.append(node)
                    except Exception as e:
                        logger.error(f"Query error for label {label}: {e}")
                        continue
        
        return results
    
    def get_neighbor_nodes(self, node_ids: List[str], 
                            relationship_types: List[str] = None,
                            max_depth: int = 2,
                            limit: int = 100) -> Dict:
        if not node_ids:
            return {"nodes": [], "edges": []}
        
        if not self.driver:
            logger.warning("Database not connected")
            return {"nodes": [], "edges": []}
        
        if relationship_types is None:
            relationship_types = ["CAUSES", "RELATED_TO", "HAS_SYMPTOM", 
                                  "REQUIRES", "PART_OF", "LEADS_TO"]
        
        rel_types_str = "|".join(relationship_types)
        
        nodes = []
        edges = []
        node_ids_set = set(node_ids)
        
        with self.driver.session(database=self.database) as session:
            query = f"""
            MATCH (start)
            WHERE start.id IN $node_ids
            CALL apoc.path.expand(start, '', '{rel_types_str}', 1, $max_depth)
            YIELD path
            RETURN path
            LIMIT $limit
            """
            
            try:
                result = session.run(
                    query, 
                    node_ids=node_ids, 
                    max_depth=max_depth,
                    limit=limit
                )
                
                for record in result:
                    path = record["path"]
                    
                    for node in path.nodes:
                        node_dict = dict(node)
                        node_dict["id"] = node.element_id
                        if node.labels:
                            node_dict["label"] = list(node.labels)[0]
                        if node.element_id not in [n["id"] for n in nodes]:
                            nodes.append(node_dict)
                        node_ids_set.add(node.element_id)
                    
                    for rel in path.relationships:
                        edge_dict = {
                            "id": rel.element_id,
                            "source": rel.start_node.element_id,
                            "target": rel.end_node.element_id,
                            "relation": rel.type,
                            "weight": dict(rel).get("weight", 1.0)
                        }
                        if edge_dict not in edges:
                            edges.append(edge_dict)
                            
            except Exception as e:
                logger.error(f"Path expansion error: {e}")
                return self._get_neighbor_nodes_simple(node_ids, max_depth)
        
        return {"nodes": nodes, "edges": edges}
    
    def _get_neighbor_nodes_simple(self, node_ids: List[str], 
                                    max_depth: int = 2) -> Dict:
        nodes = []
        edges = []
        
        with self.driver.session(database=self.database) as session:
            query = """
            MATCH (n)-[r]-(m)
            WHERE n.id IN $node_ids
            RETURN n, r, m
            LIMIT 100
            """
            
            try:
                result = session.run(query, node_ids=node_ids)
                
                for record in result:
                    n = dict(record["n"])
                    m = dict(record["m"])
                    r = record["r"]
                    
                    n["id"] = record["n"].element_id
                    m["id"] = record["m"].element_id
                    
                    if n not in nodes:
                        nodes.append(n)
                    if m not in nodes:
                        nodes.append(m)
                    
                    edge = {
                        "id": r.element_id,
                        "source": record["n"].element_id,
                        "target": record["m"].element_id,
                        "relation": r.type,
                        "weight": dict(r).get("weight", 1.0)
                    }
                    if edge not in edges:
                        edges.append(edge)
                        
            except Exception as e:
                logger.error(f"Simple neighbor query error: {e}")
        
        return {"nodes": nodes, "edges": edges}
    
    def find_paths_between_nodes(self, source_ids: List[str], target_ids: List[str],
                                  relationship_types: List[str] = None,
                                  max_length: int = 5,
                                  limit: int = 20) -> List[Dict]:
        if not source_ids or not target_ids:
            return []
        
        if not self.driver:
            logger.warning("Database not connected")
            return []
        
        if relationship_types is None:
            relationship_types = ["CAUSES", "RELATED_TO", "HAS_SYMPTOM", 
                                  "REQUIRES", "PART_OF", "LEADS_TO"]
        
        paths = []
        
        with self.driver.session(database=self.database) as session:
            query = """
            MATCH path = (start)-[*1..$max_length]-(end)
            WHERE start.id IN $source_ids AND end.id IN $target_ids
            WITH path, length(path) AS len
            ORDER BY len ASC
            LIMIT $limit
            RETURN path, len
            """
            
            try:
                result = session.run(
                    query,
                    source_ids=source_ids,
                    target_ids=target_ids,
                    max_length=max_length,
                    limit=limit
                )
                
                for record in result:
                    path = record["path"]
                    path_nodes = []
                    path_edges = []
                    
                    for node in path.nodes:
                        node_dict = dict(node)
                        node_dict["id"] = node.element_id
                        if node.labels:
                            node_dict["label"] = list(node.labels)[0]
                        path_nodes.append(node_dict)
                    
                    for rel in path.relationships:
                        path_edges.append({
                            "source": rel.start_node.element_id,
                            "target": rel.end_node.element_id,
                            "relation": rel.type,
                            "weight": dict(rel).get("weight", 1.0)
                        })
                    
                    paths.append({
                        "nodes": path_nodes,
                        "edges": path_edges,
                        "length": record["len"]
                    })
                    
            except Exception as e:
                logger.error(f"Path finding error: {e}")
        
        return paths
    
    def get_fault_chain(self, fault_keywords: List[str], max_depth: int = 3) -> Dict:
        """获取故障传播链路"""
        if not self.driver:
            logger.warning("Database not connected")
            return {"nodes": [], "edges": [], "fault_chains": []}
        
        fault_nodes = self.search_nodes_by_keywords(
            fault_keywords, 
            node_labels=["Fault", "Symptom", "Failure"],
            limit=20
        )
        
        if not fault_nodes:
            return {"nodes": [], "edges": [], "fault_chains": []}
        
        fault_ids = [node.get("id") for node in fault_nodes if node.get("id")]
        
        subgraph = self.get_neighbor_nodes(
            fault_ids,
            relationship_types=["CAUSES", "LEADS_TO", "RELATED_TO"],
            max_depth=max_depth
        )
        
        fault_chains = self._extract_fault_chains(subgraph["nodes"], subgraph["edges"])
        
        return {
            "nodes": subgraph["nodes"],
            "edges": subgraph["edges"],
            "fault_chains": fault_chains
        }
    
    def _extract_fault_chains(self, nodes: List[Dict], edges: List[Dict]) -> List[Dict]:
        from collections import defaultdict
        
        adjacency = defaultdict(list)
        for edge in edges:
            adjacency[edge["source"]].append(edge)
        
        fault_nodes = [n for n in nodes if n.get("label") in ["Fault", "Symptom", "Failure"]]
        
        chains = []
        for start_node in fault_nodes:
            visited = set()
            self._dfs_fault_chain(
                start_node["id"], 
                adjacency, 
                nodes, 
                visited, 
                [], 
                chains
            )
        
        chains.sort(key=lambda x: x["length"], reverse=True)
        return chains[:10]
    
    def _dfs_fault_chain(self, current_id: str, adjacency: Dict, nodes: List[Dict],
                          visited: set, current_chain: List, chains: List):
        if current_id in visited:
            return
        
        visited.add(current_id)
        
        current_node = next((n for n in nodes if n["id"] == current_id), None)
        if current_node:
            current_chain.append(current_node)
        
        if len(current_chain) >= 2:
            chains.append({
                "nodes": list(current_chain),
                "length": len(current_chain)
            })
        
        for edge in adjacency[current_id]:
            self._dfs_fault_chain(
                edge["target"], 
                adjacency, 
                nodes, 
                visited, 
                current_chain, 
                chains
            )
        
        if current_node:
            current_chain.pop()
        visited.remove(current_id)
    
    def execute_custom_query(self, query: str, parameters: Dict = None) -> List[Dict]:
        if not self.driver:
            logger.warning("Database not connected")
            return []
        
        if parameters is None:
            parameters = {}
        
        results = []
        
        with self.driver.session(database=self.database) as session:
            try:
                result = session.run(query, parameters)
                for record in result:
                    results.append(dict(record))
            except Exception as e:
                logger.error(f"Custom query error: {e}")
        
        return results


def get_graph_database_client(uri: str, user: str, password: str, 
                               database: str = "neo4j") -> GraphDatabaseClient:
    return GraphDatabaseClient(uri, user, password, database)
