import Link from "next/link";
import { AddRepositoryForm } from "@/components/AddRepositoryForm";

export default function NewRepositoryPage() {
  return (
    <div className="grid" style={{ gap: 20 }}>
      <section>
        <Link className="badge" href="/dashboard">← Volver</Link>
        <h1>Agregar repositorio</h1>
        <p className="muted">
          Ingresa un nombre para la demo y la URL GitHub del repositorio que procesará el backend.
        </p>
      </section>

      <section className="card" style={{ padding: 24, maxWidth: 720 }}>
        <AddRepositoryForm />
      </section>
    </div>
  );
}
