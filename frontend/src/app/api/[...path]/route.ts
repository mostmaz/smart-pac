// Same-origin proxy: the browser calls /api/* on the web app, which forwards to the FastAPI
// backend (API_INTERNAL_URL, read at runtime). Used when NEXT_PUBLIC_API_BASE is empty,
// e.g. the single-container Render deployment. No CORS needed.
import type { NextRequest } from "next/server";

export const dynamic = "force-dynamic";
const API = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
const PASS_REQ = ["authorization", "content-type", "accept"];
const PASS_RES = ["content-type", "content-disposition", "www-authenticate"];

async function proxy(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const url = `${API}/api/${path.map(encodeURIComponent).join("/")}${req.nextUrl.search}`;
  const headers = new Headers();
  for (const h of PASS_REQ) {
    const v = req.headers.get(h);
    if (v) headers.set(h, v);
  }
  const hasBody = !["GET", "HEAD"].includes(req.method);
  let res: Response;
  try {
    res = await fetch(url, { method: req.method, headers, body: hasBody ? await req.arrayBuffer() : undefined, cache: "no-store" });
  } catch {
    return Response.json({ detail: { code: "api_unavailable", message: "The API is starting or unavailable. Try again in a moment." } }, { status: 503 });
  }
  const out = new Headers();
  for (const h of PASS_RES) {
    const v = res.headers.get(h);
    if (v) out.set(h, v);
  }
  return new Response(res.body, { status: res.status, headers: out });
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };
