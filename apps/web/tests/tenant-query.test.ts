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
