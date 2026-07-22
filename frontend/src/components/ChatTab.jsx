import React, { useState, useRef, useEffect } from "react";
import { sendChatMessage } from "../utils/api";

export default function ChatTab({ onSelectCitation }) {
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Hello! I am PlantBrain. Ask me about Compressor-C104 specifications, Pump-P102 inspection criteria, compliance gaps, or historical failure patterns.",
      citations: [],
      confidence: 1.0
    }
  ]);
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef(null);

  const quickPrompts = [
    "What is the recommended lube oil grade for Compressor C-104?",
    "Why did Compressor C-104 trip in July 2025?",
    "Are there any compliance gaps for Pump-P102?",
    "Show recurring failure patterns on rotating assets"
  ];

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleSubmit = async (e, textOverride = "") => {
    if (e) e.preventDefault();
    const searchQuery = textOverride || query;
    if (!searchQuery.trim() || isLoading) return;

    // Add User message
    const userMsg = { role: "user", content: searchQuery };
    setMessages((prev) => [...prev, userMsg]);
    setQuery("");
    setIsLoading(true);

    try {
      const data = await sendChatMessage(searchQuery);
      
      const assistantMsg = {
        role: "assistant",
        content: data.answer,
        citations: data.citations || [],
        confidence: data.confidence_score,
        lowConfidence: data.low_confidence_warning
      };
      
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (error) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `❌ Error: ${error.message || "Failed to process request."}`,
          citations: []
        }
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const getConfidenceClass = (conf) => {
    if (conf >= 0.8) return "high";
    if (conf >= 0.5) return "medium";
    return "low";
  };

  return (
    <div className="chat-window">
      <div className="chat-messages">
        {messages.map((msg, idx) => (
          <div key={idx} className={`chat-bubble ${msg.role}`}>
            <div>
              {msg.content.split("\n").map((para, pIdx) => {
                if (!para.trim()) return null;
                // Basic markdown checks for rendering headers/list items
                if (para.startsWith("###")) {
                  return <h3 key={pIdx} style={{ margin: "12px 0 6px 0", color: "#60a5fa" }}>{para.replace("###", "").trim()}</h3>;
                }
                if (para.startsWith("-") || para.startsWith("*")) {
                  return (
                    <ul key={pIdx}>
                      <li>{para.replace(/^[-*]\s*/, "").trim()}</li>
                    </ul>
                  );
                }
                // Handle basic numbered lists
                if (/^\d+\./.test(para)) {
                  return (
                    <ol key={pIdx}>
                      <li>{para.replace(/^\d+\.\s*/, "").trim()}</li>
                    </ol>
                  );
                }
                return <p key={pIdx}>{para}</p>;
              })}
            </div>
            
            {msg.role === "assistant" && msg.citations.length > 0 && (
              <div className="meta-block">
                <div className="citations-list">
                  <span style={{ color: "#9ca3af", marginRight: "4px" }}>Citations:</span>
                  {msg.citations.map((cit, cIdx) => (
                    <button 
                      key={cIdx} 
                      className="citation-pill"
                      onClick={() => onSelectCitation(cit)}
                    >
                      {cit.source.replace(".txt", "").replace(".json", "")}
                    </button>
                  ))}
                </div>
                
                {msg.confidence !== undefined && (
                  <div className={`confidence-badge ${getConfidenceClass(msg.confidence)}`}>
                    Relevance Score: <span>{(msg.confidence * 100).toFixed(0)}%</span>
                  </div>
                )}
              </div>
            )}
            
            {msg.lowConfidence && (
              <div style={{ color: "#ef4444", fontSize: "0.75rem", marginTop: "6px", fontWeight: "600" }}>
                ⚠️ Flagged: Low Retrieval Confidence
              </div>
            )}
          </div>
        ))}
        {isLoading && (
          <div className="chat-bubble assistant" style={{ fontStyle: "italic", color: "#9ca3af" }}>
            PlantBrain is querying multi-agent index...
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <div style={{ marginBottom: "16px" }}>
        <p style={{ fontSize: "0.75rem", color: "#9ca3af", marginBottom: "6px" }}>Suggested Technical Queries:</p>
        <div className="suggested-pills">
          {quickPrompts.map((p, idx) => (
            <button
              key={idx}
              className="suggested-pill"
              onClick={() => handleSubmit(null, p)}
              disabled={isLoading}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={(e) => handleSubmit(e)} className="chat-input-bar">
        <input
          type="text"
          className="chat-input"
          placeholder="Ask a technical question (e.g. 'oil grade for C-104')..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={isLoading}
        />
        <button type="submit" className="chat-send-btn" disabled={isLoading || !query.trim()}>
          Query
        </button>
      </form>
    </div>
  );
}
