import Link from "next/link";
import { redirect } from "next/navigation";
import { getSessionUser } from "@/lib/auth";
import { LogoutButton } from "@/components/LogoutButton";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const user = await getSessionUser();
  if (!user) redirect("/login");

  return (
    <main>
      <header style={{ borderBottom: "1px solid var(--border)", background: "rgba(2,6,23,.78)" }}>
        <div className="container" style={{ height: 72, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <Link href="/dashboard" style={{ fontWeight: 900 }}>Code Research Demo</Link>
          <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
            <span className="muted">{user}</span>
            <LogoutButton />
          </div>
        </div>
      </header>
      <div className="container" style={{ padding: "30px 0" }}>{children}</div>
    </main>
  );
}
