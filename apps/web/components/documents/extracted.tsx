"use client"
import { useState } from "react"
import Image from "next/image"
import { AlertTriangle, FileSpreadsheet, ShieldAlert, ZoomIn, ZoomOut } from "lucide-react"
import type {
  CapabilityDownload,
  DocumentExtracted,
  EvidenceAnchor,
  ExtractedPage,
  ExtractedRow,
} from "@/lib/core.generated"
import { useApp } from "@/lib/app"
import { formatVnd } from "@/lib/design/money"
import { Badge, Button, Empty, Status } from "@/components/ui"
import { Results, useResource } from "@/components/catalog/api"
import { Grid } from "@/components/catalog/shared"
import { reason } from "@/components/catalog/reasons"

function formatBps(bps: number) {
  return (bps / 100).toFixed(1) + "%"
}

function formatBboxStyle(bbox: number[]) {
  if (bbox.length !== 4) return undefined
  const [x0, y0, x1, y1] = bbox
  const left = Math.max(0, Math.min(100, x0 / 10))
  const top = Math.max(0, Math.min(100, y0 / 10))
  const width = Math.max(1, Math.min(100 - left, (x1 - x0) / 10))
  const height = Math.max(1, Math.min(100 - top, (y1 - y0) / 10))
  return {
    left: left + "%",
    top: top + "%",
    width: width + "%",
    height: height + "%",
  }
}

function PagePreview({
  documentId,
  page,
  highlights,
  zoom,
}: {
  documentId: string
  page: ExtractedPage
  highlights: EvidenceAnchor[]
  zoom: number
}) {
  const { t } = useApp()
  const hasImage = !!(page.previewPath || page.artifactKey)
  const imageQuery = useResource<CapabilityDownload>(
    "documents/" + documentId + "/pages/" + page.pageNo + "/image-url",
    {},
    hasImage,
  )
  const token = imageQuery.data?.data.token

  if (!hasImage) {
    return (
      <div className="doc-preview-fallback">
        <FileSpreadsheet size={24} aria-hidden="true" />
        <p className="small muted">
          {t(
            "Structured tabular source (no raster image). Inspect sheet and cell anchors on the right.",
            "Nguồn bảng tính có cấu trúc (không có ảnh quét). Xem neo trang tính và ô ở cột bên phải.",
          )}
        </p>
      </div>
    )
  }

  return (
    <Results query={imageQuery}>
      {token ? (
        <div className="doc-preview-scroll">
          <div className="doc-preview-canvas" style={{ width: zoom + "%" }}>
            <Image
              src={"/api/storage/download/" + encodeURIComponent(token)}
              alt={t(`Sanitized page ${page.pageNo} preview`, `Xem trước trang ${page.pageNo} đã làm sạch`)}
              width={page.widthPx ?? 1240}
              height={page.heightPx ?? 1754}
              unoptimized
              className="doc-preview-img"
            />
            {highlights.map((anchor) => {
              const box = formatBboxStyle(anchor.bboxMilli)
              if (!box) return null
              return (
                <div
                  key={anchor.evidenceId}
                  className="doc-bbox"
                  style={box}
                  title={anchor.evidenceId + " · " + anchor.rawText}
                />
              )
            })}
          </div>
        </div>
      ) : (
        <Empty title={t("Page preview unavailable", "Chưa có ảnh xem trước trang")} />
      )}
    </Results>
  )
}

export function ExtractedWorkspace({ data }: { data: DocumentExtracted }) {
  const { t, locale, date } = useApp()
  const vnd = (val: string | null) => (val ? formatVnd(val, locale) : "—")
  const { document: doc, runs, headers, pages, extractedRows, evidenceAnchors, extractionSummary } = data
  const [selectedRowKey, setSelectedRowKey] = useState(extractedRows[0]?.sourceRowKey ?? "")
  const [activePageNo, setActivePageNo] = useState(pages[0]?.pageNo ?? 1)
  const [zoom, setZoom] = useState(100)

  const anchorById = new Map(evidenceAnchors.map((a) => [a.evidenceId, a]))
  const selectedRow: ExtractedRow | undefined =
    extractedRows.find((r) => r.sourceRowKey === selectedRowKey) ?? extractedRows[0]
  const selectedAnchors = (selectedRow?.evidenceIds ?? [])
    .map((id) => anchorById.get(id))
    .filter((a): a is EvidenceAnchor => Boolean(a))
  const currentPage = pages.find((p) => p.pageNo === activePageNo) ?? pages[0]
  const pageHighlights = selectedAnchors.filter((a) => a.pageNo === currentPage?.pageNo && a.bboxMilli.length === 4)
  const header = headers[0]

  function selectRow(row: ExtractedRow) {
    setSelectedRowKey(row.sourceRowKey)
    const firstAnchorWithPage = row.evidenceIds
      .map((id) => anchorById.get(id))
      .find((a) => a?.pageNo != null)
    if (firstAnchorWithPage?.pageNo) setActivePageNo(firstAnchorWithPage.pageNo)
  }

  return (
    <div className="stack">
      {extractionSummary.promptInjectionFlags.length > 0 && (
        <div role="alert" className="notice danger row">
          <ShieldAlert size={18} aria-hidden="true" />
          <div>
            <strong>
              {t(
                "Prompt-injection text detected and isolated as untrusted data",
                "Phát hiện văn bản tiêm lệnh và đã cô lập như dữ liệu không tin cậy",
              )}
            </strong>
            <div className="small">
              {extractionSummary.promptInjectionFlags.join(" · ")}
            </div>
          </div>
        </div>
      )}

      <section className="panel stack">
        <div className="between">
          <div>
            <h2>{t("Extraction summary & header", "Tổng hợp trích xuất & tiêu đề")}</h2>
            <p className="small muted">
              {t("Method", "Phương thức")}: {extractionSummary.extractionMethod} ·{" "}
              {t("Extraction score (not calibrated match probability)", "Điểm trích xuất (không phải xác suất khớp)")}:{" "}
              <strong>{formatBps(extractionSummary.confidenceBps)}</strong>
            </p>
          </div>
          <div className="row">
            <Status value={extractionSummary.extractionStatus} />
            <Badge tone="neutral">
              {extractionSummary.rowCount} {t("rows", "dòng")}
            </Badge>
            {extractionSummary.warningCount > 0 && (
              <Badge tone="warning">
                {extractionSummary.warningCount} {t("warnings", "cảnh báo")}
              </Badge>
            )}
            {extractionSummary.blockingIssueCount > 0 && (
              <Badge tone="danger">
                {extractionSummary.blockingIssueCount} {t("blocking", "chặn")}
              </Badge>
            )}
          </div>
        </div>

        {header && (
          <dl className="master-details">
            <div>
              <dt>{t("Supplier", "Nhà cung cấp")}</dt>
              <dd>{header.supplierName || "—"}</dd>
            </div>
            <div>
              <dt>{t("Reference No.", "Số chứng từ")}</dt>
              <dd>{header.referenceNo || "—"}</dd>
            </div>
            <div>
              <dt>{t("Issue / valid until", "Ngày phát hành / hiệu lực")}</dt>
              <dd>{[header.issueDate, header.validUntil].filter(Boolean).join(" → ") || "—"}</dd>
            </div>
            <div>
              <dt>{t("Net total (VND)", "Tổng trước thuế (VND)")}</dt>
              <dd className="numeric">{vnd(header.netTotalVnd)}</dd>
            </div>
            <div>
              <dt>{t("Tax total (VND)", "Thuế (VND)")}</dt>
              <dd className="numeric">{vnd(header.taxTotalVnd)}</dd>
            </div>
            <div>
              <dt>{t("Gross total (VND)", "Tổng thanh toán (VND)")}</dt>
              <dd className="numeric">{vnd(header.grossTotalVnd)}</dd>
            </div>
            <div>
              <dt>{t("Header provenance", "Nguồn trích xuất tiêu đề")}</dt>
              <dd>
                <Status value={header.provenance} /> · {formatBps(header.confidenceBps)}
              </dd>
            </div>
          </dl>
        )}

        {extractionSummary.issues.length > 0 && (
          <div className="stack">
            {extractionSummary.issues.map((issue, idx) => (
              <div
                key={issue.code + idx}
                className={issue.severity === "ERROR" ? "notice danger row" : "notice warning row"}
              >
                <AlertTriangle size={16} aria-hidden="true" />
                <div>
                  <strong>{issue.code}</strong> · {reason(issue.code, t) ?? issue.message}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="doc-workbench" aria-label={t("Document extraction workbench", "Bàn làm việc trích xuất chứng từ")}>
        <div className="panel stack doc-pane">
          <div className="between">
            <h3>{t("Source preview", "Xem trước nguồn")}</h3>
            {currentPage && (currentPage.previewPath || currentPage.artifactKey) && (
              <div className="row">
                <Button
                  size="sm"
                  variant="outline"
                  aria-label={t("Zoom out", "Thu nhỏ")}
                  onClick={() => setZoom((z) => Math.max(75, z - 25))}
                >
                  <ZoomOut />
                </Button>
                <span className="small numeric">{zoom}%</span>
                <Button
                  size="sm"
                  variant="outline"
                  aria-label={t("Zoom in", "Phóng to")}
                  onClick={() => setZoom((z) => Math.min(150, z + 25))}
                >
                  <ZoomIn />
                </Button>
              </div>
            )}
          </div>
          {pages.length > 0 && (
            <div className="pills" role="group" aria-label={t("Document pages", "Các trang chứng từ")}>
              {pages.map((p) => (
                <button
                  key={p.pageNo}
                  type="button"
                  aria-pressed={p.pageNo === currentPage?.pageNo}
                  onClick={() => setActivePageNo(p.pageNo)}
                >
                  {t("Page", "Trang")} {p.pageNo} ({p.routing})
                </button>
              ))}
            </div>
          )}
          {currentPage ? (
            <>
              <div className="small muted">
                {t("Routing", "Định tuyến")}: {currentPage.routing} · {t("Text quality", "Chất lượng chữ")}:{" "}
                {formatBps(currentPage.textQualityBps)}
                {currentPage.rotationDeg !== 0 && ` · ${currentPage.rotationDeg}°`}
              </div>
              <PagePreview documentId={doc.id} page={currentPage} highlights={pageHighlights} zoom={zoom} />
            </>
          ) : (
            <Empty title={t("No rendered pages", "Chưa có trang được kết xuất")} />
          )}
        </div>

        <div className="panel stack doc-pane">
          <div className="between">
            <h3>{t("Extracted rows", "Dòng đã trích xuất")}</h3>
            <span className="small muted">
              {t("Select a row to inspect evidence", "Chọn dòng để xem bằng chứng")}
            </span>
          </div>
          {extractedRows.length ? (
            <div className="table-wrap master-grid" role="region" tabIndex={0} aria-label={t("Extracted rows", "Dòng đã trích xuất")}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">#</th>
                    <th scope="col">{t("Product & identity", "Sản phẩm & định danh")}</th>
                    <th scope="col" className="number">{t("Qty", "SL")}</th>
                    <th scope="col" className="number">{t("Unit price", "Đơn giá")}</th>
                    <th scope="col">{t("Flags", "Cảnh báo")}</th>
                  </tr>
                </thead>
                <tbody>
                  {extractedRows.map((row) => {
                    const active = row.sourceRowKey === selectedRow?.sourceRowKey
                    return (
                      <tr key={row.sourceRowKey} className={active ? "doc-row-selected" : undefined}>
                        <td className="numeric">{row.ordinal}</td>
                        <td>
                          <button
                            type="button"
                            className="link doc-row-btn"
                            aria-pressed={active}
                            onClick={() => selectRow(row)}
                          >
                            {row.rawName || row.normalizedName || row.sourceRowKey}
                          </button>
                          <div className="small muted">
                            {[
                              ...row.ingredientsRaw,
                              ...row.strengthRaw,
                              row.dosageForm,
                              row.packRaw,
                            ]
                              .filter(Boolean)
                              .join(" · ") || "—"}
                          </div>
                        </td>
                        <td className="number">{row.qtyPacks ?? "—"}</td>
                        <td className="number">{vnd(row.unitPriceVnd)}</td>
                        <td>
                          <div className="row">
                            <Status value={row.provenance} />
                            {row.warnings.map((wCode) => (
                              <Badge key={wCode} tone="warning">
                                {wCode}
                              </Badge>
                            ))}
                            {row.promptInjectionFlags.map((flag) => (
                              <Badge key={flag} tone="danger">
                                {flag}
                              </Badge>
                            ))}
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <Empty title={t("No extracted rows yet", "Chưa có dòng trích xuất")} />
          )}
        </div>

        <div className="panel stack doc-pane">
          <h3>{t("Row & evidence inspector", "Chi tiết dòng & bằng chứng")}</h3>
          {selectedRow ? (
            <>
              <dl className="master-details">
                <div>
                  <dt>{t("Raw product text", "Tên gốc trên chứng từ")}</dt>
                  <dd>{selectedRow.rawName || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Normalized text", "Tên chuẩn hóa")}</dt>
                  <dd>{selectedRow.normalizedName || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Supplier SKU / Barcode", "Mã NCC / Mã vạch")}</dt>
                  <dd>{[selectedRow.supplierSku, selectedRow.barcode].filter(Boolean).join(" · ") || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Manufacturer / Pack", "Nhà sản xuất / Quy cách")}</dt>
                  <dd>{[selectedRow.manufacturer, selectedRow.packRaw].filter(Boolean).join(" · ") || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Lot / Expiry", "Số lô / Hạn dùng")}</dt>
                  <dd>{[selectedRow.lotNumber, selectedRow.expiryDate].filter(Boolean).join(" · ") || "—"}</dd>
                </div>
                <div>
                  <dt>{t("Line total (VND)", "Thành tiền (VND)")}</dt>
                  <dd className="numeric">{vnd(selectedRow.lineTotalVnd)}</dd>
                </div>
              </dl>

              <div className="stack">
                <h4>{t("Linked evidence anchors", "Neo bằng chứng liên kết")}</h4>
                {selectedAnchors.length ? (
                  selectedAnchors.map((anchor) => (
                    <div className="doc-anchor-card" key={anchor.evidenceId}>
                      <div className="between small">
                        <strong>{anchor.evidenceId}</strong>
                        <Badge tone="neutral">{anchor.sourceType}</Badge>
                      </div>
                      <div className="small muted">
                        {[
                          anchor.pageNo != null ? `${t("Page", "Trang")} ${anchor.pageNo}` : null,
                          anchor.sheetName ? `${t("Sheet", "Trang tính")} ${anchor.sheetName}` : null,
                          anchor.cellRef ? `${t("Cell", "Ô")} ${anchor.cellRef}` : null,
                          anchor.bboxMilli.length === 4 ? `bbox [${anchor.bboxMilli.join(",")}]` : null,
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </div>
                      <p className="doc-hash">{anchor.rawText}</p>
                      {anchor.pageNo != null && (
                        <Button size="sm" variant="outline" onClick={() => setActivePageNo(anchor.pageNo!)}>
                          {t("Focus page", "Xem trang")} {anchor.pageNo}
                        </Button>
                      )}
                    </div>
                  ))
                ) : (
                  <p className="small muted">{t("No evidence anchors linked.", "Chưa có neo bằng chứng liên kết.")}</p>
                )}
              </div>
            </>
          ) : (
            <Empty title={t("Select a row to inspect", "Chọn một dòng để kiểm tra")} />
          )}
        </div>
      </section>

      {runs.length > 0 && (
        <section className="panel stack">
          <h2>{t("Extraction runs & provenance", "Lịch sử lần chạy trích xuất")}</h2>
          <Grid
            name={t("Document runs", "Các lần chạy trích xuất")}
            rows={runs}
            identify={(r) => r.id}
            columns={[
              [
                t("Run", "Lần chạy"),
                (r) => (
                  <div className="row">
                    <strong>#{r.runNo}</strong>
                    {r.isCurrent && <Badge tone="success">{t("Current", "Hiện tại")}</Badge>}
                  </div>
                ),
              ],
              [t("Status", "Trạng thái"), (r) => <Status value={r.status} />],
              [t("Method", "Phương thức"), (r) => r.extractionMethod],
              [t("Parser / Model", "Bộ phân tích / Mô hình"), (r) => `${r.parserVersion} · ${r.modelVersion}`],
              [t("Prompt version", "Phiên bản prompt"), (r) => r.promptVersion],
              [t("Completed", "Hoàn tất"), (r) => (r.completedAt ? date(r.completedAt) : "—")],
            ]}
          />
        </section>
      )}
    </div>
  )
}
