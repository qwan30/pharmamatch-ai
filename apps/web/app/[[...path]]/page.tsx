import { Suspense } from "react"
import { Client } from "@/components/client"
export default function Page() {
  return (
    <Suspense>
      <Client />
    </Suspense>
  )
}
