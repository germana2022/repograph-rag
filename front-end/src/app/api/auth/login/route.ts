import { NextResponse } from "next/server";
import { createSession, loginDemo } from "@/lib/auth";

export async function POST(request: Request) {
  const body = await request.json().catch(() => ({}));
  const username = String(body.username ?? "");
  const password = String(body.password ?? "");

  const ok = await loginDemo(username, password);

  if (!ok) {
    return NextResponse.json({ success: false, error: "Credenciales inválidas" }, { status: 401 });
  }

  await createSession(username);
  return NextResponse.json({ success: true });
}
