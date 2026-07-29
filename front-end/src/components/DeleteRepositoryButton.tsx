"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export function DeleteRepositoryButton({ repositoryId }: { repositoryId: string }) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);

  async function remove() {
    if (!confirm("¿Borrar este repositorio procesado?")) return;

    setLoading(true);
    const response = await fetch(`/api/repositories/${repositoryId}`, { method: "DELETE" });
    const body = await response.json().catch(() => ({}));
    setLoading(false);

    if (!response.ok) {
      alert(body.error ?? "No se pudo borrar");
      return;
    }

    router.refresh();
  }

  return (
    <button className="btn danger" disabled={loading} onClick={remove}>
      {loading ? "Borrando..." : "Borrar"}
    </button>
  );
}
