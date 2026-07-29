"use client";

import { useState, type FormEvent } from "react";

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sourcesJson?: string | null;
  warningsJson?: string | null;
};

export function ChatClient({
  repositoryId,
  conversationId,
  initialMessages
}: {
  repositoryId: string;
  conversationId: string;
  initialMessages: Message[];
}) {
  const [messages, setMessages] = useState<Message[]>(initialMessages);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();

    const trimmed = question.trim();
    if (!trimmed) return;

    setLoading(true);
    setQuestion("");

    setMessages((current) => [
      ...current,
      {
        id: `local-${Date.now()}`,
        role: "user",
        content: trimmed
      }
    ]);

    const response = await fetch(`/api/repositories/${repositoryId}/chat`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ conversationId, question: trimmed })
    });

    const body = await response.json().catch(() => ({}));
    setLoading(false);

    if (!response.ok) {
      setMessages((current) => [
        ...current,
        {
          id: `error-${Date.now()}`,
          role: "assistant",
          content: body.error ?? "No se pudo consultar el backend"
        }
      ]);
      return;
    }

    setMessages(body.messages);
  }

  return (
    <section className="card" style={{ padding: 20 }}>
      <div className="grid" style={{ maxHeight: "60vh", overflow: "auto", paddingRight: 6 }}>
        {messages.length === 0 && (
          <div className="card-soft" style={{ padding: 18 }}>
            <strong>Preguntas sugeridas</strong>
            <ul className="muted">
              <li>Resume la arquitectura del repositorio.</li>
              <li>Qué endpoints expone este proyecto?</li>
              <li>Qué frameworks y base de datos usa?</li>
              <li>Revisa los riesgos técnicos principales.</li>
            </ul>
          </div>
        )}

        {messages.map((message) => (
          <article
            key={message.id}
            className="card-soft"
            style={{
              padding: 16,
              background: message.role === "user" ? "rgba(14,116,144,.42)" : "rgba(30,41,59,.72)"
            }}
          >
            <strong>{message.role === "user" ? "Tú" : "Asistente RAG"}</strong>
            <div style={{ whiteSpace: "pre-wrap", marginTop: 8 }}>{message.content}</div>

            {message.sourcesJson && (
              <details style={{ marginTop: 12 }}>
                <summary className="muted">Sources</summary>
                <pre>{JSON.stringify(JSON.parse(message.sourcesJson), null, 2)}</pre>
              </details>
            )}

            {message.warningsJson && (
              <details style={{ marginTop: 12 }}>
                <summary className="muted">Warnings</summary>
                <pre>{JSON.stringify(JSON.parse(message.warningsJson), null, 2)}</pre>
              </details>
            )}
          </article>
        ))}

        {loading && <p className="muted">Consultando /api/v1/ask...</p>}
      </div>

      <form className="grid" onSubmit={submit} style={{ marginTop: 16 }}>
        <textarea
          className="textarea"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="Pregunta algo sobre este repositorio..."
        />
        <button className="btn" disabled={loading}>
          {loading ? "Enviando..." : "Enviar pregunta"}
        </button>
      </form>
    </section>
  );
}
