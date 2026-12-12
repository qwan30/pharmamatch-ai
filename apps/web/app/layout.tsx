import "@fontsource-variable/inter/wght.css"
import "@/styles/base.css"
import type { Metadata } from "next"
export const metadata: Metadata = {
  title: "PharmaMatch AI",
  description: "Pharmacy procurement workspace",
  robots: { index: false, follow: false },
}
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  )
}
