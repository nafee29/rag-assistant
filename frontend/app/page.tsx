import { Welcome } from "@/components/Welcome";
import { Workspace } from "@/components/Workspace";
import { usesGoogle } from "@/lib/auth";
import { signedInPerson } from "@/lib/person";

export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const person = await signedInPerson();
  if (!person) return <Welcome google={usesGoogle()} failed={Boolean((await searchParams).error)} />;
  if (person === "offline") {
    return <p className="p-8">The server is not ready yet. Please reload in a minute.</p>;
  }
  return <Workspace person={person} />;
}
