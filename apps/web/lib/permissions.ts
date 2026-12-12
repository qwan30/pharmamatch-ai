import type { Actor, Role } from "./model"
export const hasRole = (actor: Actor, ...roles: Role[]) => roles.some((r) => actor.roles.includes(r))
export class DomainError extends Error {
  constructor(
    public code: string,
    public status = 422,
  ) {
    super(code)
  }
}
export function requireRole(actor: Actor, ...roles: Role[]) {
  if (!hasRole(actor, ...roles)) throw new DomainError("FORBIDDEN", 403)
}
export function check(valid: unknown, code: string, status = 422): asserts valid {
  if (!valid) throw new DomainError(code, status)
}
export function find<T extends { id: string }>(items: T[], id: string): T {
  const item = items.find((row) => row.id === id)
  check(item, "NOT_FOUND", 404)
  return item
}
export function nextId(prefix: string, items: { id: string }[]) {
  return prefix + "-" + (Math.max(1000, ...items.map((item) => Number(item.id.split("-").at(-1)) || 0)) + 1)
}
