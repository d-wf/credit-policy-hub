"use client";

import { FormEvent, useState } from "react";
import { Citation, streamPolicyQuery } from "@/lib/sse";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function PolicyDeskPage() {
  const [query, setQuery] = useState("");
  const [answer, setAnswer] = useState("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [cached, setCached] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  async function handleSeedSample() {
    setStatusMessage(null);
    const response = await fetch(`${API_URL}/v1/documents/ingest`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document: {
          doc_id: "cmn-4966-sample",
          title: "CMN 4.966 Stage 3 Provisioning Policy",
          source_code: "CMN-4966",
          version: "2026.1",
          content:
            "Stage 3 expected credit loss applies after 90 days past due or borrower default. " +
            "Example entity 12.ABC.345/01DE-99 requires committee sign-off before restructuring.",
        },
      }),
    });
    if (response.ok) {
      setStatusMessage("Sample CMN-4966 policy indexed (PII masked).");
    } else {
      setStatusMessage(`Ingest failed (${response.status}).`);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!query.trim() || loading) return;

    setLoading(true);
    setAnswer("");
    setCitations([]);
    setCached(null);
    setStatusMessage(null);

    try {
      await streamPolicyQuery(API_URL, query, 5, {
        onToken: (token) => setAnswer((prev) => prev + token),
        onCitations: (items) => setCitations(items),
        onDone: (meta) => setCached(meta.cached),
      });
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : "Query error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main style={{ maxWidth: 960, margin: "0 auto", padding: "32px 20px" }}>
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 24,
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: 24 }}>Credit Policy Hub</h1>
          <p style={{ margin: "4px 0 0", color: "var(--muted)", fontSize: 14 }}>
            Hybrid search across underwriting manuals and BCB/CMN circulars
          </p>
        </div>
        <button
          type="button"
          onClick={handleSeedSample}
          style={{
            padding: "8px 14px",
            borderRadius: 6,
            border: "1px solid var(--border)",
            background: "var(--surface)",
            cursor: "pointer",
            fontSize: 13,
            fontWeight: 500,
          }}
        >
          Index Sample Policy
        </button>
      </header>

      <form onSubmit={handleSubmit} style={{ display: "flex", gap: 10, marginBottom: 16 }}>
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask about CMN 4.966 Stage 3, SCR 3040, or collateral rules..."
          style={{
            flex: 1,
            padding: "10px 14px",
            borderRadius: 6,
            border: "1px solid var(--border)",
            fontSize: 15,
            background: "var(--surface)",
          }}
        />
        <button
          type="submit"
          disabled={loading}
          style={{
            padding: "10px 18px",
            borderRadius: 6,
            border: "none",
            background: "var(--primary)",
            color: "#ffffff",
            fontWeight: 600,
            cursor: loading ? "not-allowed" : "pointer",
          }}
        >
          {loading ? "Searching..." : "Ask"}
        </button>
      </form>

      {statusMessage && (
        <p style={{ fontSize: 13, color: "var(--muted)", marginBottom: 16 }}>{statusMessage}</p>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "1fr", gap: 20 }}>
        <section
          style={{
            background: "var(--surface)",
            border: "1px solid var(--border)",
            borderRadius: 8,
            padding: 20,
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
            <strong style={{ fontSize: 14 }}>Answer</strong>
            {cached !== null && (
              <span
                style={{
                  fontSize: 12,
                  padding: "2px 8px",
                  borderRadius: 999,
                  background: "var(--badge-bg)",
                  color: "var(--badge-text)",
                }}
              >
                {cached ? "Cached" : "Live"}
              </span>
            )}
          </div>
          <p style={{ margin: 0, color: answer ? "var(--text)" : "var(--muted)", fontSize: 15 }}>
            {answer || "Submit a policy question to stream grounded clauses."}
          </p>
        </section>

        <section
          style={{
            background: "var(--surface)",
            border: "1px solid var(--border)",
            borderRadius: 8,
            padding: 20,
          }}
        >
          <strong style={{ display: "block", fontSize: 14, marginBottom: 12 }}>
            Cited Clauses ({citations.length})
          </strong>
          {citations.length === 0 ? (
            <p style={{ margin: 0, color: "var(--muted)", fontSize: 14 }}>No citations yet.</p>
          ) : (
            <ul style={{ listStyle: "none", padding: 0, margin: 0, display: "grid", gap: 12 }}>
              {citations.map((item) => (
                <li
                  key={item.chunk_id}
                  style={{
                    border: "1px solid var(--border)",
                    borderRadius: 6,
                    padding: 12,
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                    <strong>
                      [{item.source_code}] {item.title}
                    </strong>
                    <span style={{ color: "var(--muted)" }}>score {item.score.toFixed(3)}</span>
                  </div>
                  <p style={{ margin: "6px 0 0", fontSize: 14, color: "var(--muted)" }}>
                    {item.snippet}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </main>
  );
}
