import { NextRequest, NextResponse } from "next/server"
import { DomainError, check } from "@/lib/permissions"
import { errors } from "./operations"
import { z } from "zod"
export const browserCookie = "pm-local"
export function isLocal(req: NextRequest) {
  const host = req.headers.get("host") ?? ""
  return (
    (process.env.PHARMAMATCH_DEMO === "1" ||
      (process.env.NODE_ENV === "development" && process.env.PHARMAMATCH_DEMO !== "0")) &&
    /^(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$/.test(host) &&
    !req.headers.has("forwarded") &&
    (!req.headers.get("x-forwarded-for") ||
      ["::1", "127.0.0.1", "::ffff:127.0.0.1"].includes(req.headers.get("x-forwarded-for")!)) &&
    (!req.headers.get("x-forwarded-host") || req.headers.get("x-forwarded-host") === host)
  )
}
export function json(body: unknown, status = 200) {
  return NextResponse.json(body, {
    status,
    headers: { "Cache-Control": "private, no-store", Vary: "Cookie" },
  })
}
export function failure(e: unknown) {
  const err =
    e instanceof DomainError
      ? e
      : e instanceof z.ZodError || e instanceof SyntaxError
        ? new DomainError("INVALID")
        : new DomainError("UNAVAILABLE", 503)
  if (err.status === 503)
    console.error("Workspace unavailable", e instanceof Error ? e.name : "service error")
  return json(
    {
      code: err.code,
      detail: Object.hasOwn(errors, err.code) ? errors[err.code] : errors.INVALID,
    },
    err.status,
  )
}
export async function readJsonText(req: NextRequest, limit: number) {
  const origin = req.headers.get("origin")
  check(origin && origin === req.nextUrl.protocol + "//" + req.headers.get("host"), "FORBIDDEN", 403)
  check(req.headers.get("content-type")?.split(";")[0] === "application/json", "INVALID", 415)
  check(Number(req.headers.get("content-length")) <= limit, "TOO_LARGE", 413)
  const reader = req.body?.getReader()
  check(reader, "INVALID", 400)
  const parts: Buffer[] = []
  let bytes = 0
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    bytes += value.byteLength
    if (bytes > limit) {
      await reader.cancel()
      throw new DomainError("TOO_LARGE", 413)
    }
    parts.push(Buffer.from(value))
  }
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(Buffer.concat(parts))
  } catch {
    throw new DomainError("INVALID", 400)
  }
}
export async function readJson(req: NextRequest, limit: number): Promise<unknown> {
  return JSON.parse(await readJsonText(req, limit))
}
export async function readAction(req: NextRequest) {
  return z
    .strictObject({
      action: z.string().min(1).max(80),
      payload: z.record(z.string(), z.unknown()),
    })
    .parse(await readJson(req, 36 * 1024 * 1024))
}
