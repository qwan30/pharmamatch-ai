import { QueryClient } from "@tanstack/react-query"
import { it, expect } from "vitest"
import { tenantQueryKey } from "@/lib/query/keys"

it("keeps each pharmacy's session and rows distinct until switch invalidation", async () => {
  const client = new QueryClient()
  for (const tenant of ["hanoi", "saigon"]) {
    client.setQueryData(tenantQueryKey(tenant, "session"), { tenant })
    client.setQueryData(tenantQueryKey(tenant, "workspace"), [tenant])
  }
  expect(client.getQueryCache().getAll()).toHaveLength(4)
  expect(client.getQueryData(tenantQueryKey("hanoi", "session"))).toEqual({ tenant: "hanoi" })
  expect(client.getQueryData(tenantQueryKey("saigon", "workspace"))).toEqual(["saigon"])
  await client.cancelQueries()
  client.clear()
  expect(client.getQueryCache().getAll()).toHaveLength(0)
})

it("invalidates every page of one organization's catalog without invalidating other organizations", async () => {
  const client = new QueryClient()
  const first = tenantQueryKey("north", "master", "catalog/skus?limit=10")
  const more = tenantQueryKey("north", "master", "catalog/skus?limit=10&cursor=next")
  const other = tenantQueryKey("south", "master", "catalog/skus?limit=10")
  client.setQueryData(first, "first")
  client.setQueryData(more, "more")
  client.setQueryData(other, "other")
  expect(client.getQueryData(first)).toBe("first")
  await client.invalidateQueries({ queryKey: tenantQueryKey("north", "master") })
  expect(client.getQueryState(first)?.isInvalidated).toBe(true)
  expect(client.getQueryState(more)?.isInvalidated).toBe(true)
  expect(client.getQueryState(other)?.isInvalidated).toBe(false)
})
