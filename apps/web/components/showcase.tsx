"use client"
import { useState } from "react"
import { PageHeader, Button, Status, Modal, Search, Empty } from "./ui"
import { statuses } from "@/lib/labels"
import { useApp } from "@/lib/app"
import { Summary } from "@/features/approvals/summary"
export default function Showcase() {
  const { w } = useApp()
  const [text, search] = useState("")
  const [open, show] = useState(false)
  return (
    <>
      <PageHeader title="Component showcase" subtitle="Development workspace" />
      <Summary items={w.orders.filter((o) => o.submitted)} />
      <div className="panel stack">
        <h2>Controls</h2>
        <div className="row">
          <Search value={text} onChange={search} placeholder="Filter states" />
          <Button onClick={() => show(true)}>Confirm</Button>
          <Button disabled>Loading…</Button>
          <Button variant="danger" onClick={() => search("")}>
            Reset
          </Button>
        </div>
        <div className="row">
          {Object.keys(statuses)
            .filter((s) => s.includes(text.toUpperCase()))
            .map((s) => (
              <Status key={s} value={s} />
            ))}
        </div>
        <div className="notice danger">Unable to load record</div>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Code</th>
              <th>Warehouse</th>
            </tr>
          </thead>
          <tbody>
            {w.warehouses.map((h) => (
              <tr key={h.id}>
                <td>{h.code}</td>
                <td>{h.name}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Empty title="No matching records" />
      <Modal open={open} onClose={() => show(false)} title="Confirm action">
        <Button onClick={() => show(false)}>Close</Button>
      </Modal>
    </>
  )
}
