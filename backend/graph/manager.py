import networkx as nx
from backend.graph.extractor import extractor

class GraphManager:
    def __init__(self):
        self.graph = nx.DiGraph()

    def build_graph_from_chunks(self, chunks: list[dict]):
        """Populate the NetworkX graph by running extraction over all document chunks."""
        self.graph.clear()
        
        for chunk in chunks:
            extracted = extractor.extract_from_chunk(
                chunk_id=chunk["id"],
                content=chunk["content"],
                metadata=chunk["metadata"]
            )
            
            # Add nodes
            for node in extracted["nodes"]:
                node_id = node["id"]
                node_type = node["type"]
                node_label = node["label"]
                node_props = node.get("properties", {})
                
                # If node exists, update properties, otherwise create it
                if self.graph.has_node(node_id):
                    self.graph.nodes[node_id]["properties"].update(node_props)
                else:
                    self.graph.add_node(
                        node_id, 
                        label=node_label, 
                        type=node_type, 
                        properties=node_props
                    )
                    
            # Add edges
            for edge in extracted["edges"]:
                source = edge["source"]
                target = edge["target"]
                edge_type = edge["type"]
                edge_props = edge.get("properties", {})
                
                # Check if both nodes exist in graph (precautionary)
                if not self.graph.has_node(source):
                    self.graph.add_node(source, label=source, type="Unknown", properties={})
                if not self.graph.has_node(target):
                    self.graph.add_node(target, label=target, type="Unknown", properties={})
                    
                self.graph.add_edge(
                    source,
                    target,
                    key=f"{source}-{target}-{edge_type}",
                    type=edge_type,
                    properties=edge_props
                )

    def get_subgraph_by_element(self, element_id: str, depth=1) -> dict:
        """Find a subgraph centered on a specific node up to N steps away."""
        if not self.graph.has_node(element_id):
            # Try fuzzy search in nodes
            matches = [n for n in self.graph.nodes if element_id.lower() in n.lower()]
            if matches:
                element_id = matches[0]
            else:
                return {"nodes": [], "links": []}
                
        # Use single_source_shortest_path_length to find all nodes within 'depth' steps
        undirected_version = self.graph.to_undirected()
        lengths = nx.single_source_shortest_path_length(undirected_version, element_id, cutoff=depth)
        subgraph_nodes = list(lengths.keys())
        
        subgraph = self.graph.subgraph(subgraph_nodes)
        
        # Format output for frontend force-directed layout (D3/JSON)
        nodes_list = []
        for node_id, data in subgraph.nodes(data=True):
            nodes_list.append({
                "id": node_id,
                "label": data.get("label", node_id),
                "type": data.get("type", "Unknown"),
                "properties": data.get("properties", {})
            })
            
        links_list = []
        for u, v, data in subgraph.edges(data=True):
            links_list.append({
                "source": u,
                "target": v,
                "type": data.get("type", "CONNECTED"),
                "properties": data.get("properties", {})
            })
            
        return {
            "nodes": nodes_list,
            "links": links_list
        }

    def get_full_graph_json(self) -> dict:
        """Export the entire graph as a serializable dict."""
        nodes_list = []
        for node_id, data in self.graph.nodes(data=True):
            nodes_list.append({
                "id": node_id,
                "label": data.get("label", node_id),
                "type": data.get("type", "Unknown"),
                "properties": data.get("properties", {})
            })
            
        links_list = []
        for u, v, data in self.graph.edges(data=True):
            links_list.append({
                "source": u,
                "target": v,
                "type": data.get("type", "CONNECTED"),
                "properties": data.get("properties", {})
            })
            
        return {
            "nodes": nodes_list,
            "links": links_list
        }

# Singleton graph manager instance
graph_manager = GraphManager()
