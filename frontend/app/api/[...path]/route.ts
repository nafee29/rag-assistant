import { auth } from "@/lib/auth";

export const dynamic = "force-dynamic";

/** Pass a request on to the Python API with a short-lived token that says who is asking. */
async function forward(request: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const path = (await params).path.map(encodeURIComponent).join("/");
  const headers = new Headers();
  for (const name of ["content-type", "range"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  // Read the session first: asking for a token without one throws.
  if (await auth().api.getSession({ headers: request.headers })) {
    const { token } = await auth().api.getToken({ headers: request.headers });
    headers.set("authorization", `Bearer ${token}`);
  }
  try {
    const reply = await fetch(
      `${process.env.API_URL ?? "http://localhost:8000"}/${path}${new URL(request.url).search}`,
      {
        method: request.method,
        headers,
        body: request.body,
        cache: "no-store",
        redirect: "manual",
        signal: request.signal,
        // Required by Node.js to send a body without loading it all into memory first.
        duplex: "half",
      } as RequestInit,
    );
    const replyHeaders = new Headers(reply.headers);
    // fetch has already unpacked the body, so these no longer describe it.
    for (const name of ["content-encoding", "content-length", "transfer-encoding", "connection"])
      replyHeaders.delete(name);
    return new Response(reply.body, { status: reply.status, headers: replyHeaders });
  } catch (error) {
    if (request.signal.aborted) return new Response(null, { status: 499 });
    console.error("The API did not answer:", error);
    return Response.json({ detail: "Can't reach the server." }, { status: 502 });
  }
}

export { forward as DELETE, forward as GET, forward as PATCH, forward as POST, forward as PUT };
