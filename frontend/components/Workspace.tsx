"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import { Chat } from "@/components/Chat";
import { Documents } from "@/components/Documents";
import type { Citation, Person } from "@/lib/api";

// The PDF viewer needs browser features, so it is never rendered on the server.
const PdfPanel = dynamic(() => import("@/components/PdfPanel"), { ssr: false });

export function Workspace({ person }: { person: Person }) {
  const [source, setSource] = useState<Citation | null>(null);

  return (
    <div className="flex h-dvh flex-col md:flex-row">
      <Documents person={person} />
      <main className="min-h-0 min-w-0 flex-1">
        <Chat onOpenSource={setSource} />
      </main>
      {source && <PdfPanel source={source} onClose={() => setSource(null)} />}
    </div>
  );
}
