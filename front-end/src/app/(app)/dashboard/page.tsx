import Link from "next/link";
import { prisma } from "@/lib/prisma";
import { healthCheck } from "@/lib/backend";
import { DeleteRepositoryButton } from "@/components/DeleteRepositoryButton";
import { formatDate, hostFromUrl, shortId } from "@/lib/format";

export default async function DashboardPage() {
  const [repositories, totalMessages, health] = await Promise.all([
    prisma.repository.findMany({
      orderBy: { createdAt: "desc" },
      include: {
        conversations: {
          include: {
            messages: true
          }
        }
      }
    }),
    prisma.message.count(),
    healthCheck()
  ]);

  const readyCount = repositories.filter((repo) => repo.status === "READY").length;
  const totalChunks = repositories.reduce((sum, repo) => sum + (repo.chunksCount ?? 0), 0);
  const lastRepo = repositories[0];

  return (
    <div className="grid" style={{ gap: 24 }}>
      <section style={{ display: "flex", justifyContent: "space-between", gap: 16, flexWrap: "wrap" }}>
        <div>
          <span className="badge">Backend {health.ok ? "OK" : "No disponible"}</span>
          <h1 style={{ marginBottom: 8 }}>Dashboard</h1>
          <p className="muted">
            Resumen de repositorios procesados y acceso rápido al chat RAG.
          </p>
          {!health.ok && <p className="error">{health.error}</p>}
        </div>
        <div style={{ display: "flex", gap: 10, alignItems: "start" }}>
          <Link className="btn" href="/repositories/new">Agregar repositorio</Link>
        </div>
      </section>

      <section className="kpi-grid">
        <div className="card-soft" style={{ padding: 18 }}>
          <p className="muted">Repositorios</p>
          <h2>{repositories.length}</h2>
        </div>
        <div className="card-soft" style={{ padding: 18 }}>
          <p className="muted">Listos</p>
          <h2>{readyCount}</h2>
        </div>
        <div className="card-soft" style={{ padding: 18 }}>
          <p className="muted">Chunks indexados</p>
          <h2>{totalChunks || "—"}</h2>
        </div>
        <div className="card-soft" style={{ padding: 18 }}>
          <p className="muted">Mensajes chat</p>
          <h2>{totalMessages}</h2>
        </div>
      </section>

      <section className="card" style={{ padding: 20 }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 16, alignItems: "center", marginBottom: 12 }}>
          <div>
            <h2 style={{ marginBottom: 4 }}>Repositorios procesados</h2>
            <p className="muted" style={{ margin: 0 }}>
              Último: {lastRepo ? lastRepo.name : "sin procesamientos"}
            </p>
          </div>
        </div>

        {repositories.length === 0 ? (
          <div className="card-soft" style={{ padding: 24 }}>
            <h3>No hay repositorios todavía</h3>
            <p className="muted">Agrega un repositorio desde GitHub para iniciar la demo.</p>
            <Link className="btn" href="/repositories/new">Agregar repositorio</Link>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Nombre</th>
                  <th>GitHub</th>
                  <th>analysis_id</th>
                  <th>Perfil</th>
                  <th>Estado</th>
                  <th>Creado</th>
                  <th>Acciones</th>
                </tr>
              </thead>
              <tbody>
                {repositories.map((repo) => (
                  <tr key={repo.id}>
                    <td><strong>{repo.name}</strong></td>
                    <td className="muted">{hostFromUrl(repo.githubUrl)}</td>
                    <td className="muted">{shortId(repo.analysisId)}</td>
                    <td>{repo.profileType ?? "unknown"}</td>
                    <td><span className="badge">{repo.status}</span></td>
                    <td className="muted">{formatDate(repo.createdAt)}</td>
                    <td>
                      <div style={{ display: "flex", gap: 8 }}>
                        <Link className="btn" href={`/repositories/${repo.id}/chat`}>Chat</Link>
                        <DeleteRepositoryButton repositoryId={repo.id} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
