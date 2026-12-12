"use client"
import { useApp } from "@/lib/app"
import { Empty } from "@/components/ui"
import { Catalog, ProductDetails, ProductForm, ImportPreview } from "./catalog"
import { Offers, Compare } from "./offers"
import { Suppliers, SupplierDetail } from "./suppliers"
import { Inbox, Details } from "./inbox"
import { Queue, Review } from "./review"
import { reviewRoute, projectReviewDocuments } from "./format"
import { allowed } from "@/lib/navigation"
import "./records.css"

export default function Records() {
  const { path, w, t, actor } = useApp()
  const [, base, id, detail, extra] = path.split("/")
  const reviewDocs = allowed(actor, "/documents") ? w.documents : projectReviewDocuments(w.documents)
  const missing = <Empty title={t("Record not found", "Không tìm thấy bản ghi")} />
  if (extra) return missing
  switch (base) {
    case "catalog": {
      if (id === "imports") {
        const batch = w.imports.find((b) => b.id === detail)
        return batch ? <ImportPreview key={batch.id} batch={batch} /> : missing
      }
      if (detail) return missing
      if (!id) return <Catalog />
      if (id === "new") return <ProductForm />
      const product = w.products.find((p) => p.id === id)
      return product ? <ProductDetails key={id} product={product} /> : missing
    }
    case "documents": {
      if (!id) return <Inbox />
      const doc = (detail === "review" ? reviewDocs : w.documents).find((d) => d.id === id)
      if (!doc) return missing
      return detail === "review" ? <Review key={id} doc={doc} /> : detail ? missing : <Details key={id} doc={doc} />
    }
    case "review": {
      if (detail) return missing
      if (!id) return <Queue documents={reviewDocs} />
      const task = reviewRoute(reviewDocs, id)
      if (!task) return missing
      return <Review key={id} doc={task.doc} taskRow={task.row.id} />
    }
    case "offers":
      return detail ? missing : id === "compare" ? <Compare /> : id ? missing : <Offers />
    case "suppliers": {
      if (detail) return missing
      if (!id) return <Suppliers />
      const supplier = w.suppliers.find((s) => s.id === id)
      return supplier ? <SupplierDetail key={id} supplier={supplier} /> : missing
    }
    default:
      return missing
  }
}
