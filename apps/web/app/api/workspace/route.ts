import type { NextRequest } from "next/server"
import { configured, serviceView, serviceAction } from "@/server/identity"
import { openWorkspace, update } from "@/server/store"
import { browserCookie, json, isLocal, readAction, failure } from "@/server/transport"
import { check } from "@/lib/permissions"
export const runtime = "nodejs"
export async function GET(req: NextRequest) {
  try {
    if (configured()) return await serviceView(req)
    check(isLocal(req), "UNAVAILABLE", 503)
    const { id, ...view } = openWorkspace(
      req.cookies.get(browserCookie)?.value,
      req.nextUrl.searchParams.has("login"),
    )
    const res = json(view)
    res.cookies.set(browserCookie, id, {
      httpOnly: true,
      sameSite: "lax",
      secure: req.nextUrl.protocol === "https:",
      path: "/",
      maxAge: 86400,
    })
    return res
  } catch (e) {
    return failure(e)
  }
}
export async function POST(req: NextRequest) {
  try {
    if (configured()) return await serviceAction(req, await readAction(req))
    check(isLocal(req), "UNAVAILABLE", 503)
    const id = req.cookies.get(browserCookie)?.value
    check(id, "SESSION", 401)
    return json(update(id, req.headers, await readAction(req)))
  } catch (e) {
    return failure(e)
  }
}
