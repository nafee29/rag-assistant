import { headers } from "next/headers";
import type { Person } from "@/lib/api";
import { auth } from "@/lib/auth";

/** Who is signed in, for pages. "offline" means that the Python API did not answer. */
export async function signedInPerson(): Promise<Person | "offline" | null> {
  const request = await headers();
  const session = await auth().api.getSession({ headers: request });
  if (!session) return null;
  const { token } = await auth().api.getToken({ headers: request });
  const reply = await fetch(`${process.env.API_URL ?? "http://localhost:8000"}/me`, {
    headers: { authorization: `Bearer ${token}` },
    cache: "no-store",
  }).catch(() => null);
  if (!reply?.ok) return "offline";
  const { role } = (await reply.json()) as Pick<Person, "role">;
  return { email: session.user.email, role };
}
