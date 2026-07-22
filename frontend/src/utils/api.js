const API_BASE = "http://localhost:8000/api";

export async function sendChatMessage(query, sessionId = "default") {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ query, session_id: sessionId }),
  });
  if (!response.ok) {
    const errorData = await response.json();
    throw new Error(errorData.detail || "Chat error occurred");
  }
  return await response.json();
}

export async function fetchGraph(query = "") {
  const url = query ? `${API_BASE}/graph?query=${encodeURIComponent(query)}` : `${API_BASE}/graph`;
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error("Failed to fetch knowledge graph data");
  }
  return await response.json();
}

export async function fetchComplianceGaps() {
  const response = await fetch(`${API_BASE}/compliance`);
  if (!response.ok) {
    throw new Error("Failed to fetch compliance gaps");
  }
  return await response.json();
}

export async function fetchFailurePatterns() {
  const response = await fetch(`${API_BASE}/patterns`);
  if (!response.ok) {
    throw new Error("Failed to fetch failure pattern analysis");
  }
  return await response.json();
}

export async function fetchEvalReport() {
  const response = await fetch(`${API_BASE}/eval`);
  if (!response.ok) {
    throw new Error("Failed to fetch evaluation report");
  }
  return await response.json();
}

export async function triggerReingestion() {
  const response = await fetch(`${API_BASE}/ingest`, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error("Failed to run ingestion pipeline");
  }
  return await response.json();
}
