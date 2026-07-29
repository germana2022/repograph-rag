import { SignJWT, jwtVerify } from "jose";
import { cookies } from "next/headers";

const COOKIE_NAME = "demo_session";

function getSecret(): Uint8Array {
  return new TextEncoder().encode(
    process.env.JWT_SECRET ?? "change-me-demo-secret-at-least-32-chars"
  );
}

export async function loginDemo(username: string, password: string): Promise<boolean> {
  return (
    username === (process.env.DEMO_USERNAME ?? "admin") &&
    password === (process.env.DEMO_PASSWORD ?? "Admin123!")
  );
}

export async function createSession(username: string): Promise<void> {
  const token = await new SignJWT({ username })
    .setProtectedHeader({ alg: "HS256" })
    .setIssuedAt()
    .setExpirationTime("8h")
    .sign(getSecret());

  const cookieStore = await cookies();
  cookieStore.set(COOKIE_NAME, token, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 60 * 60 * 8
  });
}

export async function clearSession(): Promise<void> {
  const cookieStore = await cookies();
  cookieStore.delete(COOKIE_NAME);
}

export async function getSessionUser(): Promise<string | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get(COOKIE_NAME)?.value;
  if (!token) return null;

  try {
    const { payload } = await jwtVerify(token, getSecret());
    return typeof payload.username === "string" ? payload.username : null;
  } catch {
    return null;
  }
}

export async function requireSession(): Promise<string> {
  const user = await getSessionUser();
  if (!user) throw new Error("Unauthorized");
  return user;
}
