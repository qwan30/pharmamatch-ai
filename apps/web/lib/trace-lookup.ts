import { z } from "zod"

export const traceLookup = z.discriminatedUnion("kind", [
  z.object({ kind: z.literal("document"), id: z.guid() }),
  z.object({ kind: z.literal("job"), id: z.guid() }),
  z.object({ kind: z.literal("request"), id: z.string().regex(/^[A-Za-z0-9._-]{1,80}$/) }),
])
