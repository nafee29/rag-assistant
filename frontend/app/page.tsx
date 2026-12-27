import { Welcome } from "@/components/Welcome";
import { Workspace } from "@/components/Workspace";
import { signedInPerson } from "@/lib/person";

export default async function Home() {
  const person = await signedInPerson();
  if (!person) return <Welcome />;
  if (person === "offline") {
    return <p className="p-8">The server is not ready yet. Please reload in a minute.</p>;
  }
  return <Workspace person={person} />;
}
