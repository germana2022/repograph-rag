"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

export function AddRepositoryForm() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");

    const response = await fetch("/api/repositories/process", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ name, githubUrl })
    });

    const body = await response.json().catch(() => ({}));
    setLoading(false);

    if (!response.ok) {
      setError(body.error ?? "No se pudo procesar el repositorio");
      return;
    }

    router.push("/dashboard");
    router.refresh();
  }

  return (
    <form className="grid" onSubmit={submit}>
      <div>
        <label className="label">Nombre del procesamiento</label>
        <input
          className="input"
          placeholder="Challenge 2"
          value={name}
          required
          onChange={(e) => setName(e.target.value)}
        />
      </div>

      <div>
        <label className="label">URL GitHub</label>
        <input
          className="input"
          placeholder="https://github.com/org/repository"
          value={githubUrl}
          required
          onChange={(e) => setGithubUrl(e.target.value)}
        />
      </div>

      {error && <p className="error">{error}</p>}

      <div style={{ display: "flex", gap: 10 }}>
        <button className="btn" disabled={loading}>
          {loading ? "Procesando..." : "Procesar"}
        </button>
        <Link className="btn secondary" href="/dashboard">Cancelar</Link>
      </div>
    </form>
  );
}
