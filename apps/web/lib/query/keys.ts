export function tenantQueryKey(activeTenantId: string, resource: "session" | "workspace") {
  return ["tenant", activeTenantId, resource] as const
}
