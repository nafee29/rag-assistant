import { redirect } from "next/navigation";
import { ShareRequests } from "@/components/ShareRequests";
import { UsageReport } from "@/components/UsageReport";
import { signedInPerson } from "@/lib/person";

export default async function Admin() {
  const person = await signedInPerson();
  // Only tidiness: the API itself refuses everyone who is not an admin.
  if (!person || person === "offline" || person.role !== "admin") redirect("/");
  return (
    <main className="mx-auto max-w-4xl space-y-10 px-6 py-8">
      <header className="flex items-baseline justify-between">
        <h1 className="text-xl font-semibold">Admin</h1>
        <a href="/" className="text-sm text-brand hover:underline">
          Back to your documents
        </a>
      </header>
      <ShareRequests />
      <UsageReport />
    </main>
  );
}
