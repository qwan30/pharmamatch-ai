export function subscribeTurn(stream: Pick<EventSource, "onmessage" | "close">, refresh: () => unknown) {
  let timer: ReturnType<typeof setTimeout> | undefined
  const stop = () => {
    clearTimeout(timer)
    stream.onmessage = null
    stream.close()
  }
  stream.onmessage = message => {
    try {
      const { type } = JSON.parse(message.data)
      if (type === "turn.completed" || type === "turn.error") {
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
