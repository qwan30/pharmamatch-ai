import type { NextRequest } from "next/server"
import { begin } from "@/server/identity/session"
export const runtime = "nodejs"
export async function GET(req: NextRequest) {
  try {
    return await begin(req)
  } catch {
    return new Response(null, { status: 503 })
  }
}
