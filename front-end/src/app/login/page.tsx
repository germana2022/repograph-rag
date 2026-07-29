import { redirect } from "next/navigation";
import { getSessionUser } from "@/lib/auth";
import { LoginForm } from "@/components/LoginForm";

export default async function LoginPage() {
  const user = await getSessionUser();
  if (user) redirect("/dashboard");

  return (
    <main style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <section className="card" style={{ width: "min(460px, 100%)", padding: 30 }}>
        <span className="badge">Demo UI V1.1</span>
        <h1 style={{ marginBottom: 8 }}>Code Research Graph</h1>
        <p className="muted" style={{ marginBottom: 24 }}>
          Ingresa para administrar repositorios y consultar el RAG.
        </p>
        <LoginForm />
      </section>
    </main>
  );
}
