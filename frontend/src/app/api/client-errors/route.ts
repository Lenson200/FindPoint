const sources = new Set([
  "window-error", "unhandled-rejection", "react-boundary", "operations-request",
  "enquiry-submit", "account-signin", "catalogue-load", "tracking-request",
  "preorder-request",
]);

export async function POST(request: Request) {
  if (request.headers.get("content-type") !== "application/json") {
    return new Response(null, { status: 415 });
  }
  if (!request.body) return new Response(null, { status: 400 });
  const reader = request.body.getReader();
  const chunks: Uint8Array[] = [];
  let size = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > 256) {
      await reader.cancel();
      return new Response(null, { status: 413 });
    }
    chunks.push(value);
  }
  let body: unknown;
  try {
    body = JSON.parse(new TextDecoder().decode(Buffer.concat(chunks)));
  } catch (error) {
    if (error instanceof SyntaxError) return new Response(null, { status: 400 });
    throw error;
  }
  if (
    typeof body !== "object" || body === null || !("source" in body) ||
    typeof body.source !== "string" || !sources.has(body.source)
  ) return new Response(null, { status: 400 });
  console.error(JSON.stringify({
    severity: "ERROR",
    event: "client_error",
    source: body.source,
    path: request.headers.get("referer")
      ? new URL(request.headers.get("referer")!).pathname
      : null,
  }));
  return new Response(null, { status: 204 });
}
