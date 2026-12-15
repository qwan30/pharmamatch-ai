export function buildTurnStreamUrl({
  threadId,
  turnId,
  tenant,
  lastEventId,
}: {
  threadId: string
  turnId: string
  tenant: string
  lastEventId?: string
}) {
  const params = new URLSearchParams({ thread: threadId, turn: turnId, tenant })
  if (lastEventId && /^\d{1,6}$/.test(lastEventId)) {
    params.set("lastEventId", lastEventId)
  }
  return "/api/events?" + params
}

export function subscribeTurn(
  stream: Pick<EventSource, "onmessage" | "close">,
  refresh: () => unknown,
  onEventId?: (eventId: string) => void,
) {
  let timer: ReturnType<typeof setTimeout> | undefined
  const stop = () => {
    clearTimeout(timer)
    stream.onmessage = null
    stream.close()
  }
  stream.onmessage = message => {
    try {
      const parsed = JSON.parse(message.data) as { id?: number | string; type?: string }
      const nextId =
        typeof message.lastEventId === "string" && message.lastEventId
          ? message.lastEventId
          : parsed.id !== undefined
            ? String(parsed.id)
            : ""
      if (nextId && onEventId) {
        onEventId(nextId)
      }
      if (parsed.type === "turn.completed" || parsed.type === "turn.error") {
        stop()
        void refresh()
      } else if (timer === undefined) {
        timer = setTimeout(() => {
          timer = undefined
          void refresh()
        }, 500)
      }
    } catch {
      stop()
    }
  }
  return stop
}
