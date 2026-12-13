export function tenantQueryKey(
  activeTenantId: string,
  resource: "session" | "workspace" | "master",
  ...path: string[]
) {
  return ["tenant", activeTenantId, resource, ...path] as const
}
