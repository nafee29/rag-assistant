import { headers } from "next/headers";
import { Welcome } from "@/components/Welcome";
import { Workspace } from "@/components/Workspace";
import type { Person } from "@/lib/api";
import { auth } from "@/lib/auth";

export default async function Home() {
  const request = await headers();
  const session = await auth().api.getSession({ headers: request });
  if (!session) return <Welcome />;
  const { token } = await auth().api.getToken({ headers: request });
  const reply = await fetch(`${process.env.API_URL ?? "http://localhost:8000"}/me`, {
    headers: { authorization: `Bearer ${token}` },
    cache: "no-store",
  }).catch(() => null);
  if (!reply?.ok) {
    return <p className="p-8">The server is not ready yet. Please reload in a minute.</p>;
  }
  const { role } = (await reply.json()) as Pick<Person, "role">;
  return <Workspace person={{ email: session.user.email, role }} />;
}
