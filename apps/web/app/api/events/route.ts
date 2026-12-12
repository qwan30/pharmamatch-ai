import type { NextRequest } from "next/server"
import { configured } from "@/server/identity"
import { revision } from "@/server/store"
import { isLocal, browserCookie } from "@/server/transport"
export const dynamic = "force-dynamic"
export function GET(req: NextRequest) {
  const id = req.cookies.get(browserCookie)?.value
  if (configured() || !id || !isLocal(req)) return new Response(null, { status: 401 })
  let timer: ReturnType<typeof setTimeout>
  let count = 0
  const emitter = new ReadableStream({
    start(controller) {
      const tick = () => {
        const value = revision(id)
        controller.enqueue(new TextEncoder().encode("data: " + JSON.stringify(value) + "\n\n"))
        if (!value || ++count >= 15) controller.close()
        else timer = setTimeout(tick, 4000)
      }
      tick()
    },
    cancel() {
      clearTimeout(timer)
    },
  })
  return new Response(emitter, {
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "private, no-store",
      "X-Accel-Buffering": "no",
    },
  })
}
