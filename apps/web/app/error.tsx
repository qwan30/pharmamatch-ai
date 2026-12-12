"use client"
import Link from "next/link"
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <main className="load-page">
      <div className="panel stack">
        <h1>Unable to open this view</h1>
        <p>Không thể mở trang này.</p>
        <button className="btn btn-primary" onClick={reset}>
          Try again · Thử lại
        </button>
        <Link href="/dashboard" className="link">
          Dashboard · Tổng quan
        </Link>
      </div>
    </main>
  )
}
