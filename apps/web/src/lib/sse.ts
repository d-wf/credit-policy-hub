export interface Citation {
  chunk_id: string;
  doc_id: string;
  source_code: string;
  title: string;
  snippet: string;
  score: number;
}

export interface StreamCallbacks {
  onToken: (token: string) => void;
  onCitations: (citations: Citation[]) => void;
  onDone: (meta: { cached: boolean; query: string }) => void;
}

export async function streamPolicyQuery(
  apiUrl: string,
  query: string,
  topK: number,
  callbacks: StreamCallbacks,
): Promise<void> {
  const response = await fetch(`${apiUrl}/v1/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Client-Id": "web-analyst",
    },
    body: JSON.stringify({ query, top_k: topK }),
  });

  if (!response.ok || !response.body) {
    throw new Error(`Query failed with status ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";

    for (const block of blocks) {
      let eventName = "";
      let dataLine = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) {
          eventName = line.slice(7).trim();
        } else if (line.startsWith("data: ")) {
          dataLine = line.slice(6);
        }
      }
      if (!eventName || !dataLine) continue;

      const parsed = JSON.parse(dataLine) as Record<string, unknown>;
      if (eventName === "token" && typeof parsed.token === "string") {
        callbacks.onToken(parsed.token);
      } else if (eventName === "citations" && Array.isArray(parsed.citations)) {
        callbacks.onCitations(parsed.citations as Citation[]);
      } else if (eventName === "done") {
        callbacks.onDone({
          cached: Boolean(parsed.cached),
          query: typeof parsed.query === "string" ? parsed.query : query,
        });
      }
    }
  }
}
