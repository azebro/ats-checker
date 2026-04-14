import { type NextRequest, NextResponse } from "next/server";

const API_URL = process.env.API_URL || "http://localhost:8000";

async function proxy(request: NextRequest) {
  const path = request.nextUrl.pathname;
  const search = request.nextUrl.search;
  const target = `${API_URL}${path}${search}`;

  const headers = new Headers(request.headers);
  headers.delete("host");
  headers.delete("accept-encoding");

  const hasBody = !["GET", "HEAD"].includes(request.method);

  const init: RequestInit = {
    method: request.method,
    headers,
    signal: AbortSignal.timeout(30_000),
  };

  if (hasBody && request.body) {
    init.body = request.body;
    // @ts-expect-error duplex is required for streaming request bodies
    init.duplex = "half";
  }

  try {
    const response = await fetch(target, init);

    return new NextResponse(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers: response.headers,
    });
  } catch (error) {
    const isTimeout = error instanceof DOMException && error.name === "TimeoutError";
    return NextResponse.json(
      {
        error: {
          code: isTimeout ? "gateway_timeout" : "backend_unreachable",
          message: isTimeout
            ? "The backend did not respond within 30 seconds."
            : "The backend API is not reachable. Try again shortly.",
          details: {},
        },
      },
      { status: isTimeout ? 504 : 502 }
    );
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const DELETE = proxy;
export const PATCH = proxy;
