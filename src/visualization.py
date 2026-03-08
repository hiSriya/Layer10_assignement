"""
Visualization Layer

Creates interactive visualizations of the memory graph using Plotly and web UI.
"""

import json
from pathlib import Path
from typing import Dict, List, Any
import networkx as nx
import plotly.graph_objects as go
import plotly.express as px

from ontology import MemoryGraph, Entity, Claim


class MemoryGraphVisualizer:
    """Visualizes memory graph"""
    
    def __init__(self, memory: MemoryGraph):
        self.memory = memory
        self.graph = self._build_nx_graph()
    
    def _build_nx_graph(self) -> nx.DiGraph:
        """Build NetworkX graph from memory"""
        G = nx.DiGraph()
        
        # Add entity nodes
        for entity in self.memory.entities.values():
            G.add_node(
                entity.entity_id,
                label=entity.name,
                type=entity.entity_type.value,
                title=f"{entity.entity_type.value}: {entity.name}",
                color=self._get_entity_color(entity.entity_type.value)
            )
        
        # Add claim edges
        for claim in self.memory.claims.values():
            if claim.is_current:
                G.add_edge(
                    claim.subject_id,
                    claim.object_id,
                    label=claim.predicate.value,
                    confidence=claim.confidence,
                    claim_id=claim.claim_id
                )
        
        return G
    
    @staticmethod
    def _get_entity_color(entity_type: str) -> str:
        """Get color for entity type"""
        colors = {
            'person': '#FF6B6B',
            'issue': '#4ECDC4',
            'pull_request': '#45B7D1',
            'decision': '#FFA07A',
            'component': '#98D8C8',
            'team': '#F7DC6F',
            'project': '#BB8FCE',
            'label': '#85C1E2'
        }
        return colors.get(entity_type, '#95A5A6')
    
    def visualize_graph(self, output_path: str = "data/graph_visualization.html",
                       include_isolated: bool = False) -> str:
        """Create interactive graph visualization"""
        
        G = self.graph
        if not include_isolated:
            # Remove isolated nodes
            G = G.copy()
            G.remove_nodes_from(list(nx.isolates(G)))
        
        if G.number_of_nodes() == 0:
            return "No nodes to visualize"
        
        # Use spring layout
        pos = nx.spring_layout(G, k=2, iterations=50, seed=42)
        
        # Extract edge information
        edge_x = []
        edge_y = []
        edge_labels = []
        edge_colors = []
        
        for edge in G.edges(data=True):
            x0, y0 = pos[edge[0]]
            x1, y1 = pos[edge[1]]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])
            edge_labels.append(edge[2].get('label', ''))
            confidence = edge[2].get('confidence', 0.5)
            edge_colors.append(f'rgba(100, 100, 100, {confidence})')
        
        edge_trace = go.Scatter(
            x=edge_x, y=edge_y,
            mode='lines',
            line=dict(width=1, color='#888'),
            hoverinfo='none',
            showlegend=False
        )
        
        # Extract node information
        node_x = []
        node_y = []
        node_text = []
        node_color = []
        node_size = []
        
        for node in G.nodes(data=True):
            x, y = pos[node[0]]
            node_x.append(x)
            node_y.append(y)
            
            label = node[1].get('label', node[0])
            node_text.append(label)
            node_color.append(node[1].get('color', '#95A5A6'))
            
            # Size based on degree
            degree = G.degree(node[0])
            node_size.append(10 + degree * 5)
        
        node_trace = go.Scatter(
            x=node_x, y=node_y,
            mode='markers+text',
            text=node_text,
            textposition="top center",
            hoverinfo='text',
            marker=dict(
                size=node_size,
                color=node_color,
                opacity=0.9,
                line=dict(width=2, color='white')
            ),
            showlegend=False
        )
        
        # Create figure
        fig = go.Figure(data=[edge_trace, node_trace])
        
        fig.update_layout(
            title="Memory Graph - Entities and Relationships",
            showlegend=False,
            hovermode='closest',
            margin=dict(b=20, l=5, r=5, t=40),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            plot_bgcolor='#f8f9fa',
            height=800,
            width=1200
        )
        
        fig.write_html(output_path)
        print(f"Graph visualization saved to {output_path}")
        
        return output_path
    
    def visualize_entity_details(self, entity_id: str, 
                                output_path: str = None) -> str:
        """Create detailed view of an entity and its relationships"""
        
        if entity_id not in self.memory.entities:
            return f"Entity {entity_id} not found"
        
        entity = self.memory.entities[entity_id]
        
        # Find related claims
        related_claims = [
            c for c in self.memory.claims.values()
            if c.subject_id == entity_id or c.object_id == entity_id
        ]
        
        # Create subgraph
        G = nx.DiGraph()
        G.add_node(entity_id, label=entity.name, color='red', size=30)
        
        for claim in related_claims:
            if claim.subject_id == entity_id:
                related_id = claim.object_id
                direction = "→"
            else:
                related_id = claim.subject_id
                direction = "←"
            
            related_entity = self.memory.entities.get(related_id)
            if related_entity:
                G.add_node(
                    related_id,
                    label=related_entity.name,
                    color=self._get_entity_color(related_entity.entity_type.value)
                )
                G.add_edge(claim.subject_id, claim.object_id, label=claim.predicate.value)
        
        # Layout
        pos = nx.spring_layout(G, k=2)
        
        # Build traces
        edge_x = []
        edge_y = []
        
        for edge in G.edges(data=True):
            x0, y0 = pos[edge[0]]
            x1, y1 = pos[edge[1]]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])
        
        edge_trace = go.Scatter(
            x=edge_x, y=edge_y,
            mode='lines',
            line=dict(width=2, color='#888'),
            hoverinfo='none'
        )
        
        node_x = [pos[n][0] for n in G.nodes()]
        node_y = [pos[n][1] for n in G.nodes()]
        node_colors = [G.nodes[n].get('color', '#95A5A6') for n in G.nodes()]
        node_labels = [G.nodes[n].get('label', n) for n in G.nodes()]
        
        node_trace = go.Scatter(
            x=node_x, y=node_y,
            mode='markers+text',
            text=node_labels,
            marker=dict(size=20, color=node_colors),
            textposition='top center',
            hoverinfo='text'
        )
        
        fig = go.Figure(data=[edge_trace, node_trace])
        fig.update_layout(
            title=f"Entity Details: {entity.name}",
            showlegend=False,
            hovermode='closest',
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            height=600,
            width=800
        )
        
        if not output_path:
            output_path = f"data/entity_{entity_id}.html"
        
        fig.write_html(output_path)
        return output_path
    
    def create_dashboard_html(self, output_path: str = "data/dashboard.html") -> None:
        """Create comprehensive dashboard"""
        
        stats = {
            'total_entities': len(self.memory.entities),
            'total_claims': len(self.memory.claims),
            'total_evidence': sum(len(c.evidence) for c in self.memory.claims.values()),
            'entity_types': {},
            'claim_types': {}
        }
        
        for entity in self.memory.entities.values():
            entity_type = entity.entity_type.value
            stats['entity_types'][entity_type] = stats['entity_types'].get(entity_type, 0) + 1
        
        for claim in self.memory.claims.values():
            pred = claim.predicate.value
            stats['claim_types'][pred] = stats['claim_types'].get(pred, 0) + 1
        
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Layer10 Memory System Dashboard</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 8px; margin-bottom: 30px; }}
        .header h1 {{ margin: 0; font-size: 2.5em; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin-bottom: 30px; }}
        .stat-card {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .stat-card h3 {{ margin: 0 0 10px 0; color: #333; }}
        .stat-card .number {{ font-size: 2em; color: #667eea; font-weight: bold; }}
        .section {{ background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .section h2 {{ margin-top: 0; color: #333; border-bottom: 2px solid #667eea; padding-bottom: 10px; }}
        .list {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }}
        .item {{ padding: 10px; background: #f8f9fa; border-radius: 4px; border-left: 4px solid #667eea; }}
        .item-label {{ font-weight: bold; color: #333; }}
        .item-count {{ color: #667eea; font-size: 1.2em; }}
        iframe {{ width: 100%; height: 700px; border: none; border-radius: 8px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🧠 Layer10 Memory System</h1>
            <p>Grounded Long-Term Memory via Structured Extraction & Knowledge Graph</p>
        </div>
        
        <div class="stats-grid">
            <div class="stat-card">
                <h3>Total Entities</h3>
                <div class="number">{stats['total_entities']}</div>
            </div>
            <div class="stat-card">
                <h3>Total Claims</h3>
                <div class="number">{stats['total_claims']}</div>
            </div>
            <div class="stat-card">
                <h3>Evidence Items</h3>
                <div class="number">{stats['total_evidence']}</div>
            </div>
            <div class="stat-card">
                <h3>Graph Density</h3>
                <div class="number">{len(self.memory.claims) / max(len(self.memory.entities)**2, 1):.3f}</div>
            </div>
        </div>
        
        <div class="section">
            <h2>Entity Types Distribution</h2>
            <div class="list">
"""
        
        for entity_type, count in sorted(stats['entity_types'].items(), key=lambda x: -x[1]):
            html_content += f"""
                <div class="item">
                    <div class="item-label">{entity_type}</div>
                    <div class="item-count">{count}</div>
                </div>
"""
        
        html_content += """
            </div>
        </div>
        
        <div class="section">
            <h2>Relationship Types Distribution</h2>
            <div class="list">
"""
        
        for rel_type, count in sorted(stats['claim_types'].items(), key=lambda x: -x[1])[:15]:
            html_content += f"""
                <div class="item">
                    <div class="item-label">{rel_type}</div>
                    <div class="item-count">{count}</div>
                </div>
"""
        
        html_content += """
            </div>
        </div>
        
        <div class="section">
            <h2>Memory Graph Visualization</h2>
            <p>Interactive graph showing entities and relationships</p>
            <iframe src="graph_visualization.html"></iframe>
        </div>
    </div>
</body>
</html>
"""
        
        with open(output_path, 'w') as f:
            f.write(html_content)
        
        print(f"Dashboard created at {output_path}")
