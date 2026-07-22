import React, { useState, useEffect, useRef } from "react";
import ChatTab from "./components/ChatTab";
import {
  fetchGraph,
  fetchComplianceGaps,
  fetchFailurePatterns,
  fetchEvalReport,
  triggerReingestion
} from "./utils/api";
import "./App.css";

export default function App() {
  const [activeTab, setActiveTab] = useState("chat");
  const [selectedDetail, setSelectedDetail] = useState(null);
  
  // Tab states
  const [complianceGaps, setComplianceGaps] = useState([]);
  const [failurePatterns, setFailurePatterns] = useState([]);
  const [evalReport, setEvalReport] = useState(null);
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  
  // Loading & Syncing states
  const [isLoading, setIsLoading] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState("");
  
  // Graph search & interaction state
  const [graphSearch, setGraphSearch] = useState("");
  const [simNodes, setSimNodes] = useState([]);
  const [simLinks, setSimLinks] = useState([]);
  const [draggedNode, setDraggedNode] = useState(null);
  const [hoverNode, setHoverNode] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });
  const graphContainerRef = useRef(null);

  // Width & height of graph canvas
  const width = 800;
  const height = 450;

  // Load active tab data
  useEffect(() => {
    loadTabData();
  }, [activeTab]);

  const loadTabData = async () => {
    setIsLoading(true);
    try {
      if (activeTab === "compliance") {
        const data = await fetchComplianceGaps();
        setComplianceGaps(data);
      } else if (activeTab === "patterns") {
        const data = await fetchFailurePatterns();
        setFailurePatterns(data);
      } else if (activeTab === "eval") {
        const data = await fetchEvalReport();
        setEvalReport(data);
      } else if (activeTab === "graph") {
        await loadGraphData();
      }
    } catch (err) {
      console.error("Error loading tab data:", err);
    } finally {
      setIsLoading(false);
    }
  };

  const loadGraphData = async (query = "") => {
    try {
      const data = await fetchGraph(query);
      setGraphData(data);
      initializeSimulation(data);
    } catch (err) {
      console.error("Error fetching graph:", err);
    }
  };

  const handleSync = async () => {
    setIsSyncing(true);
    setSyncMessage("Re-ingesting raw data corpus, updating indices, rebuilding graph, and running RAG eval...");
    try {
      const res = await triggerReingestion();
      setSyncMessage(`✓ Success! Ingested ${res.message.split(" ")[2]} chunks. RAG Accuracy: ${(res.evaluation_accuracy * 100).toFixed(0)}%`);
      // Refresh current tab
      await loadTabData();
    } catch (err) {
      setSyncMessage(`❌ Error: ${err.message || "Ingestion failed."}`);
    } finally {
      setTimeout(() => {
        setIsSyncing(false);
        setSyncMessage("");
      }, 4000);
    }
  };

  // Node physics simulation
  const initializeSimulation = (data) => {
    if (!data.nodes || data.nodes.length === 0) {
      setSimNodes([]);
      setSimLinks([]);
      return;
    }

    // Initialize nodes with random positions around the center
    const nodes = data.nodes.map((node) => {
      // Keep position if node is already present in simulation to avoid erratic jumps
      const existing = simNodes.find((n) => n.id === node.id);
      return {
        ...node,
        x: existing ? existing.x : width / 2 + (Math.random() - 0.5) * 300,
        y: existing ? existing.y : height / 2 + (Math.random() - 0.5) * 200,
        vx: 0,
        vy: 0
      };
    });

    const links = data.links.map((link) => ({ ...link }));
    setSimNodes(nodes);
    setSimLinks(links);
  };

  // Physics animation loop
  useEffect(() => {
    if (activeTab !== "graph" || simNodes.length === 0) return;

    let animFrameId;
    const runPhysics = () => {
      setSimNodes((prevNodes) => {
        if (prevNodes.length === 0) return prevNodes;

        // Clone nodes to update
        const nodes = prevNodes.map((n) => ({ ...n }));

        // 1. Center gravity force
        const centerX = width / 2;
        const centerY = height / 2;
        for (let n of nodes) {
          n.vx += (centerX - n.x) * 0.003;
          n.vy += (centerY - n.y) * 0.003;
        }

        // 2. Repulsion (charge) force between all nodes
        for (let i = 0; i < nodes.length; i++) {
          const n1 = nodes[i];
          for (let j = i + 1; j < nodes.length; j++) {
            const n2 = nodes[j];
            const dx = n2.x - n1.x;
            const dy = n2.y - n1.y;
            const dist = Math.sqrt(dx * dx + dy * dy) || 1;
            
            // Stronger repulsion if nodes are close
            if (dist < 150) {
              const force = (150 - dist) * 0.05;
              const fx = (dx / dist) * force;
              const fy = (dy / dist) * force;
              n1.vx -= fx;
              n1.vy -= fy;
              n2.vx += fx;
              n2.vy += fy;
            }
          }
        }

        // 3. Link (spring) attraction force along edges
        for (let link of simLinks) {
          const sourceNode = nodes.find((n) => n.id === link.source);
          const targetNode = nodes.find((n) => n.id === link.target);
          if (sourceNode && targetNode) {
            const dx = targetNode.x - sourceNode.x;
            const dy = targetNode.y - sourceNode.y;
            const dist = Math.sqrt(dx * dx + dy * dy) || 1;
            const restLength = 100;
            const force = (dist - restLength) * 0.02;
            const fx = (dx / dist) * force;
            const fy = (dy / dist) * force;
            
            sourceNode.vx += fx;
            sourceNode.vy += fy;
            targetNode.vx -= fx;
            targetNode.vy -= fy;
          }
        }

        // 4. Update coordinates & apply damping
        for (let n of nodes) {
          if (draggedNode && n.id === draggedNode.id) {
            // Dragged node follows mouse
            n.x = draggedNode.mx;
            n.y = draggedNode.my;
            n.vx = 0;
            n.vy = 0;
          } else {
            n.vx *= 0.75;
            n.vy *= 0.75;
            n.x += n.vx;
            n.y += n.vy;

            // Boundaries check
            n.x = Math.max(25, Math.min(width - 25, n.x));
            n.y = Math.max(25, Math.min(height - 25, n.y));
          }
        }

        return nodes;
      });

      animFrameId = requestAnimationFrame(runPhysics);
    };

    animFrameId = requestAnimationFrame(runPhysics);
    return () => cancelAnimationFrame(animFrameId);
  }, [activeTab, simLinks, draggedNode]);

  // Handle dragging
  const handleMouseDown = (node, e) => {
    e.preventDefault();
    const rect = graphContainerRef.current.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    setDraggedNode({ id: node.id, mx, my });
  };

  const handleMouseMove = (e) => {
    if (!draggedNode) return;
    const rect = graphContainerRef.current.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    setDraggedNode((prev) => ({ ...prev, mx, my }));
  };

  const handleMouseUp = () => {
    setDraggedNode(null);
  };

  // Node styles / colors
  const getNodeColor = (type) => {
    switch (type) {
      case "Equipment": return "#3b82f6"; // Blue
      case "Personnel": return "#10b981"; // Green
      case "RegulatoryClause": return "#8b5cf6"; // Purple
      case "MaintenanceRecord": return "#06b6d4"; // Cyan
      case "IncidentReport": return "#ef4444"; // Red
      default: return "#9ca3af"; // Gray
    }
  };

  // Handle open details drawer
  const handleOpenDetail = (title, subtitle, description, properties = {}) => {
    setSelectedDetail({ title, subtitle, description, properties });
  };

  const handleCitationClick = (citation) => {
    const properties = {
      "Source File": citation.source,
      "Document Section": citation.section,
      "Database Chunk ID": citation.chunk_id
    };
    handleOpenDetail(
      citation.section,
      `Reference: ${citation.source}`,
      citation.content_snippet || "No detailed snippet available.",
      properties
    );
  };

  const handleGraphNodeClick = (node) => {
    const props = { ...node.properties };
    let desc = "";
    if (node.type === "Equipment") {
      desc = `Asset Type: ${node.id}\nStatus: ${node.properties.status || "Active"}`;
    } else if (node.type === "Personnel") {
      desc = `Staff Role: ${node.properties.role || "Technician"}`;
    } else if (node.type === "RegulatoryClause") {
      desc = `Regulation Authority: ${node.properties.source || "Factories Act"}`;
    } else if (node.type === "MaintenanceRecord") {
      desc = `Record Details:\nTechnician: ${node.properties.technician}\nStatus: ${node.properties.status}`;
    } else if (node.type === "IncidentReport") {
      desc = `Incident Severity: ${node.properties.severity}\nOccurrence Date: ${node.properties.date}`;
    } else {
      desc = `Industrial KG Element: ${node.id}`;
    }
    
    handleOpenDetail(
      node.label,
      `Entity Class: ${node.type}`,
      desc,
      props
    );
  };

  return (
    <div className="app-container" onMouseMove={handleMouseMove} onMouseUp={handleMouseUp}>
      {/* Header */}
      <header>
        <div className="brand-section">
          <h1>
            <span style={{ fontSize: "1.6rem" }}>🧠</span> PlantBrain
          </h1>
          <p>Industrial Knowledge Intelligence & Regulatory Compliance Expert</p>
        </div>
        
        <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
          {isSyncing && (
            <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "0.8rem", color: "var(--warning)" }}>
              <span className="sync-spinner" style={{ display: "inline-block", width: "12px", height: "12px", border: "2px solid var(--warning)", borderTopColor: "transparent", borderRadius: "50%", animation: "spin 1s linear infinite" }} />
              Syncing corpus...
            </div>
          )}
          <button 
            className="chat-send-btn" 
            onClick={handleSync}
            disabled={isSyncing}
            style={{ padding: "8px 16px", borderRadius: "8px", fontSize: "0.8rem" }}
          >
            Sync Database
          </button>
        </div>
      </header>

      {/* Sync Status Banner */}
      {syncMessage && (
        <div className="glass-card" style={{ padding: "10px 16px", marginBottom: "16px", borderColor: "var(--primary-glow)", fontSize: "0.85rem", animation: "fadeIn 0.3s ease-out" }}>
          {syncMessage}
        </div>
      )}

      {/* Navigation Tab Bar */}
      <nav className="tab-navigation">
        <button 
          className={`tab-btn ${activeTab === "chat" ? "active" : ""}`}
          onClick={() => setActiveTab("chat")}
        >
          💬 Expert Copilot
        </button>
        <button 
          className={`tab-btn ${activeTab === "graph" ? "active" : ""}`}
          onClick={() => setActiveTab("graph")}
        >
          🕸️ Knowledge Graph
        </button>
        <button 
          className={`tab-btn ${activeTab === "compliance" ? "active" : ""}`}
          onClick={() => setActiveTab("compliance")}
        >
          ⚖️ Regulatory Audits
        </button>
        <button 
          className={`tab-btn ${activeTab === "patterns" ? "active" : ""}`}
          onClick={() => setActiveTab("patterns")}
        >
          ⚠️ Failure Patterns
        </button>
        <button 
          className={`tab-btn ${activeTab === "eval" ? "active" : ""}`}
          onClick={() => setActiveTab("eval")}
        >
          📊 RAG Eval Harness
        </button>
      </nav>

      {/* Main Panel Content views */}
      <main className="main-content">
        
        {/* Chat / Copilot Panel */}
        <div className={`panel-view ${activeTab === "chat" ? "active" : ""}`}>
          <div className="glass-card" style={{ flex: 1, display: "flex", flexDirection: "column" }}>
            <ChatTab onSelectCitation={handleCitationClick} />
          </div>
        </div>

        {/* Knowledge Graph Panel */}
        <div className={`panel-view ${activeTab === "graph" ? "active" : ""}`}>
          <div className="glass-card graph-viewport-wrapper">
            <div className="graph-controls">
              <input
                type="text"
                className="chat-input"
                placeholder="Fuzzy match centered subgraph (e.g. 'C-104')..."
                value={graphSearch}
                onChange={(e) => setGraphSearch(e.target.value)}
                style={{ padding: "8px 12px" }}
              />
              <button 
                className="chat-send-btn" 
                onClick={() => loadGraphData(graphSearch)}
                style={{ borderRadius: "12px", fontSize: "0.85rem" }}
              >
                Search Subgraph
              </button>
              <button 
                className="chat-send-btn" 
                onClick={() => { setGraphSearch(""); loadGraphData(""); }}
                style={{ background: "rgba(255,255,255,0.06)", border: "1px solid var(--border-glass)", color: "var(--text-main)", borderRadius: "12px", fontSize: "0.85rem" }}
              >
                Full Graph
              </button>
            </div>

            <div 
              className="graph-canvas"
              ref={graphContainerRef}
            >
              <svg width="100%" height="100%" viewBox={`0 0 ${width} ${height}`}>
                {/* Edges */}
                {simLinks.map((link, idx) => {
                  const source = simNodes.find((n) => n.id === link.source);
                  const target = simNodes.find((n) => n.id === link.target);
                  if (!source || !target) return null;
                  return (
                    <line
                      key={`edge-${idx}`}
                      x1={source.x}
                      y1={source.y}
                      x2={target.x}
                      y2={target.y}
                      stroke="rgba(255,255,255,0.15)"
                      strokeWidth="1.5"
                      markerEnd="url(#arrow)"
                    />
                  );
                })}

                {/* Nodes */}
                {simNodes.map((node) => (
                  <g key={node.id} transform={`translate(${node.x}, ${node.y})`}>
                    <circle
                      r="16"
                      fill={getNodeColor(node.type)}
                      stroke="rgba(255, 255, 255, 0.4)"
                      strokeWidth={hoverNode && hoverNode.id === node.id ? "3" : "1.5"}
                      style={{ cursor: "grab", transition: "stroke-width 0.1s" }}
                      onMouseDown={(e) => handleMouseDown(node, e)}
                      onClick={() => handleGraphNodeClick(node)}
                      onMouseEnter={(e) => {
                        setHoverNode(node);
                        const rect = graphContainerRef.current.getBoundingClientRect();
                        setTooltipPos({ x: node.x, y: node.y - 30 });
                      }}
                      onMouseLeave={() => setHoverNode(null)}
                    />
                    <text
                      dy="24"
                      textAnchor="middle"
                      fill="#f3f4f6"
                      fontSize="9px"
                      fontWeight="600"
                      style={{ pointerEvents: "none", userSelect: "none" }}
                    >
                      {node.label.length > 18 ? node.label.substring(0, 15) + "..." : node.label}
                    </text>
                  </g>
                ))}

                {/* Marker arrow definition */}
                <defs>
                  <marker
                    id="arrow"
                    viewBox="0 0 10 10"
                    refX="22"
                    refY="5"
                    markerWidth="6"
                    markerHeight="6"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 0 L 10 5 L 0 10 z" fill="rgba(255,255,255,0.3)" />
                  </marker>
                </defs>
              </svg>

              {/* Tooltip Overlay */}
              {hoverNode && (
                <div 
                  className="node-tooltip"
                  style={{
                    left: `${(tooltipPos.x / width) * 100}%`,
                    top: `${tooltipPos.y}px`,
                    transform: "translateX(-50%)"
                  }}
                >
                  <h4>{hoverNode.label}</h4>
                  <p style={{ margin: 0, fontSize: "0.75rem", color: "var(--text-muted)" }}>
                    Type: {hoverNode.type}
                  </p>
                  {Object.entries(hoverNode.properties || {}).map(([key, val]) => (
                    <div key={key} style={{ fontSize: "0.7rem", marginTop: "2px" }}>
                      <strong>{key}:</strong> {String(val)}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Legend */}
            <div className="legend">
              <div className="legend-item">
                <div className="legend-dot" style={{ backgroundColor: "#3b82f6" }} />
                <span>Equipment</span>
              </div>
              <div className="legend-item">
                <div className="legend-dot" style={{ backgroundColor: "#10b981" }} />
                <span>Personnel</span>
              </div>
              <div className="legend-item">
                <div className="legend-dot" style={{ backgroundColor: "#8b5cf6" }} />
                <span>Regulatory Clause</span>
              </div>
              <div className="legend-item">
                <div className="legend-dot" style={{ backgroundColor: "#06b6d4" }} />
                <span>Maint Record</span>
              </div>
              <div className="legend-item">
                <div className="legend-dot" style={{ backgroundColor: "#ef4444" }} />
                <span>Incident Report</span>
              </div>
            </div>
          </div>
        </div>

        {/* Regulatory Compliance Audits Panel */}
        <div className={`panel-view ${activeTab === "compliance" ? "active" : ""}`}>
          <div className="compliance-container">
            {isLoading ? (
              <p style={{ textAlign: "center", fontStyle: "italic", color: "var(--text-muted)" }}>Analyzing compliance corpus...</p>
            ) : complianceGaps.length === 0 ? (
              <div className="glass-card" style={{ textAlign: "center", padding: "32px" }}>
                <span style={{ fontSize: "2rem" }}>✅</span>
                <h3 style={{ marginTop: "12px", color: "var(--success)" }}>No Active Compliance Gaps Identified</h3>
                <p style={{ color: "var(--text-muted)", fontSize: "0.85rem", marginTop: "4px" }}>All maintenance intervals and operational procedures strictly conform to regulatory statutes.</p>
              </div>
            ) : (
              complianceGaps.map((gap) => (
                <div 
                  key={gap.gap_id} 
                  className={`glass-card gap-item severity-${gap.severity.toLowerCase()}`}
                  style={{ cursor: "pointer" }}
                  onClick={() => handleOpenDetail(gap.title, `Gap ID: ${gap.gap_id}`, gap.description, {
                    "Equipment Tag": gap.equipment_tag,
                    "Violation Type": gap.type,
                    "Severity Rating": gap.severity,
                    "Remediation Strategy": gap.remediation
                  })}
                >
                  <div className="gap-header">
                    <span className="gap-title">{gap.title}</span>
                    <span className={`gap-badge ${gap.severity.toLowerCase()}`}>{gap.severity}</span>
                  </div>
                  <div className="gap-meta">
                    Asset: <strong>{gap.equipment_tag}</strong> | ID: <code>{gap.gap_id}</code>
                  </div>
                  <p style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>{gap.description.length > 200 ? gap.description.substring(0, 200) + "..." : gap.description}</p>
                  <div className="gap-remediation">
                    <strong>Remediation:</strong> {gap.remediation}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Failure Patterns Panel */}
        <div className={`panel-view ${activeTab === "patterns" ? "active" : ""}`}>
          <div className="compliance-container">
            {isLoading ? (
              <p style={{ textAlign: "center", fontStyle: "italic", color: "var(--text-muted)" }}>Scanning incident histories...</p>
            ) : failurePatterns.length === 0 ? (
              <p style={{ textAlign: "center", color: "var(--text-muted)" }}>No recurring failure patterns surfaced.</p>
            ) : (
              failurePatterns.map((pat) => (
                <div 
                  key={pat.pattern_id}
                  className="glass-card pattern-item"
                  style={{ cursor: "pointer" }}
                  onClick={() => handleOpenDetail(pat.pattern_name, `Pattern ID: ${pat.pattern_id}`, pat.description, {
                    "Equipment Class": pat.equipment_class,
                    "Affected Assets": pat.equipment_tags.join(", "),
                    "Identified Symptoms": pat.symptoms.join("; "),
                    "Preventative Action Recommendation": pat.preventative_actions
                  })}
                >
                  <div className="gap-header">
                    <span className="gap-title">{pat.pattern_name}</span>
                    <span className="gap-badge critical">{pat.severity} RISK</span>
                  </div>
                  <div className="gap-meta">
                    Class: <strong>{pat.equipment_class}</strong> | Affected Tag(s): <code>{pat.equipment_tags.join(", ")}</code>
                  </div>
                  <p style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>{pat.description}</p>
                  
                  <div className="pattern-symptoms">
                    <span style={{ fontSize: "0.8rem", fontWeight: "600", color: "var(--warning)" }}>Correlated Failure Symptoms:</span>
                    <ul style={{ fontSize: "0.75rem", listStyleType: "square", paddingLeft: "16px" }}>
                      {pat.symptoms.map((s, idx) => (
                        <li key={idx}>{s}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="gap-remediation" style={{ borderColor: "rgba(239, 68, 68, 0.2)" }}>
                    <strong style={{ color: "var(--danger)" }}>Preventative Action:</strong> {pat.preventative_actions}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Evaluation Harness Panel */}
        <div className={`panel-view ${activeTab === "eval" ? "active" : ""}`}>
          {isLoading ? (
            <p style={{ textAlign: "center", fontStyle: "italic", color: "var(--text-muted)" }}>Running benchmark harness cell tests...</p>
          ) : !evalReport ? (
            <div className="glass-card" style={{ textAlign: "center", padding: "24px" }}>
              <p>No evaluation results available. Run database sync to generate a benchmark report.</p>
            </div>
          ) : (
            <div style={{ animation: "fadeIn 0.3s ease-out" }}>
              {/* Summary Cards Grid */}
              <div className="eval-dashboard-summary">
                <div className="eval-stat-card">
                  <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase" }}>Overall Accuracy</div>
                  <div className="eval-stat-value">{(evalReport.overall_accuracy * 100).toFixed(0)}%</div>
                  <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>Combined metrics average</div>
                </div>
                <div className="eval-stat-card">
                  <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase" }}>Keyword Score</div>
                  <div className="eval-stat-value" style={{ color: "var(--primary-hover)" }}>{(evalReport.average_keyword_score * 100).toFixed(0)}%</div>
                  <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>Domain terminology recall</div>
                </div>
                <div className="eval-stat-card">
                  <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase" }}>Citation Score</div>
                  <div className="eval-stat-value" style={{ color: "var(--success)" }}>{(evalReport.average_citation_score * 100).toFixed(0)}%</div>
                  <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>Source compliance references</div>
                </div>
                <div className="eval-stat-card">
                  <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", textTransform: "uppercase" }}>Total Queries Run</div>
                  <div className="eval-stat-value" style={{ color: "var(--warning)" }}>{evalReport.total_queries_run}</div>
                  <div style={{ fontSize: "0.7rem", color: "var(--text-muted)" }}>Benchmark QA test suite</div>
                </div>
              </div>

              {/* Table details */}
              <div className="glass-card">
                <h3 style={{ fontSize: "1rem", marginBottom: "8px" }}>Benchmark Executions</h3>
                <div style={{ overflowX: "auto" }}>
                  <table className="eval-results-table">
                    <thead>
                      <tr>
                        <th>Query Category</th>
                        <th>Benchmark Question</th>
                        <th>Keyword Match</th>
                        <th>Citation Score</th>
                        <th>Response Snippet</th>
                      </tr>
                    </thead>
                    <tbody>
                      {evalReport.results.map((res, idx) => (
                        <tr key={idx}>
                          <td style={{ fontWeight: "600", color: "var(--primary-hover)" }}>{res.category}</td>
                          <td>{res.query}</td>
                          <td>
                            <div style={{ color: res.keyword_score >= 0.8 ? "var(--success)" : res.keyword_score >= 0.5 ? "var(--warning)" : "var(--danger)" }}>
                              <strong>{(res.keyword_score * 100).toFixed(0)}%</strong>
                            </div>
                            <div style={{ fontSize: "0.65rem", color: "var(--text-muted)" }}>
                              Matched: {res.matched_keywords.join(", ") || "None"}
                            </div>
                          </td>
                          <td>
                            <div style={{ color: res.citation_score >= 0.8 ? "var(--success)" : res.citation_score >= 0.5 ? "var(--warning)" : "var(--danger)" }}>
                              <strong>{(res.citation_score * 100).toFixed(0)}%</strong>
                            </div>
                            <div style={{ fontSize: "0.65rem", color: "var(--text-muted)" }}>
                              Cited: {res.matched_sources.join(", ") || "None"}
                            </div>
                          </td>
                          <td style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{res.answer_snippet}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>

      </main>

      {/* Sliding Detail Drawer Panel */}
      {selectedDetail && (
        <div className="drawer-overlay" onClick={() => setSelectedDetail(null)}>
          <div className="drawer-content" onClick={(e) => e.stopPropagation()}>
            <div className="drawer-header">
              <div>
                <h2 style={{ fontSize: "1.2rem", fontWeight: "700" }}>{selectedDetail.title}</h2>
                <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{selectedDetail.subtitle}</span>
              </div>
              <button className="drawer-close-btn" onClick={() => setSelectedDetail(null)}>
                ✕
              </button>
            </div>
            
            <div className="drawer-body">
              <h3>Description</h3>
              <p>{selectedDetail.description}</p>

              {Object.keys(selectedDetail.properties).length > 0 && (
                <>
                  <h3 style={{ marginTop: "24px" }}>System Properties</h3>
                  <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.8rem", marginTop: "8px" }}>
                    <tbody>
                      {Object.entries(selectedDetail.properties).map(([k, v]) => (
                        <tr key={k} style={{ borderBottom: "1px solid var(--border-glass)" }}>
                          <td style={{ padding: "6px 0", color: "var(--text-muted)", fontWeight: "500", width: "40%" }}>{k}</td>
                          <td style={{ padding: "6px 0", color: "var(--text-main)", wordBreak: "break-all" }}>{String(v)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Add spin animation for sync status */}
      <style>{`
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
}
