import { NextResponse, type NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const configuredRoute =
    process.env.NEXT_PUBLIC_ADMIN_ROUTE ||
    "/findpoint-ops-744111c5934cd4da99504b2b";
  if (request.nextUrl.pathname === "/operations" && configuredRoute !== "/operations") {
    return NextResponse.redirect(new URL("/", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/operations", "/operations/:path*"],
};
