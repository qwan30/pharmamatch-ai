import { useState } from "react"
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { Plus } from "lucide-react"
import { Badge, Button, Empty, Modal, PageHeader, Status, Tabs } from "@/components/ui"
import { useApp } from "@/lib/app"
import type { Lot, StockAction } from "@/lib/model"
import { available, lotMatches, today, productAt, returned, packUnits } from "./calculations"
import { Grid, Missing, nameOf, Sku } from "./common"

type Kind = StockAction["kind"]
function StockRequest({ kind, close }: { kind: Kind; close: () => void }) {
  const { w, t, act, pending } = useApp()
  const isReturn = kind === "returns"
  const lots = w.lots.filter(
    (l) => !w.stock.some((a) => a.lotId === l.id && a.status === "SUBMITTED") && (!isReturn || l.units > 0),
  )
  const [lotId, setLotId] = useState("")
  const [quantity, setQuantity] = useState(0)
  const [minus, setMinus] = useState(isReturn)
  const lot = lots.find((l) => l.id === lotId)
  const receipts = lot
    ? w.receipts.filter(
        (r) =>
          r.status === "POSTED" &&
          !r.rejected &&
          lotMatches(lot, r) &&
          w.orders.some(
            (o) =>
              o.id === r.order &&
              o.status !== "CLOSED" &&
              o.lines.some((l) => l.sku === r.sku && (packUnits(w, l) ?? 0) * r.qty > returned(w, r)),
          ),
      )
    : []
  const delta = minus ? -quantity : quantity
  const valid = Boolean(lot && quantity > 0 && lot.units + delta >= 0 && (!isReturn || receipts.length))
  return (
    <Modal
      open
      onClose={() => {
        if (!pending) close()
      }}
      title={
        isReturn ? t("Request return", "Yêu cầu trả hàng") : t("Request adjustment", "Yêu cầu điều chỉnh")
      }
    >
      {!lots.length ? (
        <Empty title={t("No eligible lots", "Không có lô đủ điều kiện")} />
      ) : (
        <form
          className="stack"
          onSubmit={async (e) => {
            e.preventDefault()
            const data = new FormData(e.currentTarget)
            if (
              await act("purchasing.stock.request", {
                kind,
                lotId,
                receipt: data.get("receipt") ?? undefined,
                delta,
                reason: data.get("reason"),
              })
            )
              close()
          }}
        >
          <label className="field">
            {t("Lot and warehouse", "Lô và kho")}
            <select required value={lotId} onChange={(e) => setLotId(e.target.value)}>
              <option value="">{t("Select lot", "Chọn lô")}</option>
              {lots.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.lot} · {l.sku} · {nameOf(w.warehouses, l.warehouse)} · {l.id}
                </option>
              ))}
            </select>
          </label>
          {lot && (
            <>
              <div className="between">
                <Sku id={lot.sku} version={lot.skuVersion} />
                <Status value={lot.condition} />
              </div>
              {isReturn ? (
                receipts.length ? (
                  <label className="field">
                    {t("Source receipt", "Phiếu nhập gốc")}
                    <select name="receipt" required>
                      {receipts.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.id} · {r.order} · {r.qty} {t("packs", "gói")}
                        </option>
                      ))}
                    </select>
                  </label>
                ) : (
                  <p className="notice warning">
                    {t("No open receipt for this lot.", "Không có phiếu nhập đang mở cho lô này.")}
                  </p>
                )
              ) : (
                <label className="field">
                  {t("Direction", "Thay đổi")}
                  <select value={minus ? "-" : "+"} onChange={(e) => setMinus(e.target.value === "-")}>
                    <option value="+">{t("Increase", "Tăng")}</option>
                    <option value="-">{t("Decrease", "Giảm")}</option>
                  </select>
                </label>
              )}
              <label className="field">
                {t("Base units", "Đơn vị cơ sở")}
                <input
                  type="number"
                  required
                  min={1}
                  max={minus ? lot.units : 1000000000}
                  value={quantity || ""}
                  onChange={(e) => setQuantity(Number(e.target.value))}
                />
              </label>
              <label className="field">
                {t("Reason", "Lý do")}
                <textarea name="reason" required maxLength={500} />
              </label>
              <div className="notice">
                {t("Physical units after independent approval", "Tồn thực tế sau khi được phê duyệt độc lập")}{" "}
                · {lot.units} → {lot.units + delta}
              </div>
            </>
          )}
          <div className="actions">
            <Button type="submit" disabled={!valid || pending}>
              {t("Submit for approval", "Gửi phê duyệt")}
            </Button>
          </div>
        </form>
      )}
    </Modal>
  )
}

function StockList({ kind }: { kind: Kind }) {
  const { w, t, can, date } = useApp()
  const [adding, setAdding] = useState(false)
  return (
    <>
      <div className="between">
        <h2>
          {kind === "returns"
            ? t("Supplier returns", "Trả hàng nhà cung cấp")
            : t("Stock adjustments", "Điều chỉnh tồn kho")}
        </h2>
        {can("Warehouse") && (
          <Button onClick={() => setAdding(true)}>
            <Plus />
            {kind === "returns"
              ? t("Request return", "Yêu cầu trả hàng")
              : t("Request adjustment", "Yêu cầu điều chỉnh")}
          </Button>
        )}
      </div>
      <Grid
        rows={w.stock.filter((a) => a.kind === kind)}
        search={(a) => [a.id, a.lotId, a.reason, a.receipt].join(" ")}
        heads={[
          t("Request", "Yêu cầu"),
          t("Lot", "Lô"),
          t("Units", "Đơn vị"),
          t("Reason", "Lý do"),
          t("Requested by", "Người yêu cầu"),
          t("Status", "Trạng thái"),
        ]}
        render={(a) => (
          <>
            <td>
              {a.id}
              <div className="muted small">{date(a.created)}</div>
            </td>
            <td>
              {w.lots.find((l) => l.id === a.lotId)?.lot} · {a.lotId}
              {a.receipt && (
                <div>
                  <Link className="link" href={"/receipts/" + a.receipt}>
                    {a.receipt}
                  </Link>
                </div>
              )}
            </td>
            <td className="numeric">
              {a.delta > 0 ? "+" : ""}
              {a.delta}
            </td>
            <td>{a.reason}</td>
            <td>{nameOf(w.members, a.author)}</td>
            <td>
              <Status value={a.status} />
              {a.decidedBy ? (
                <div>{nameOf(w.members, a.decidedBy)}</div>
              ) : (
                can("Approver") && (
                  <div>
                    <Link href="/approvals" className="link">
                      {t("Review", "Xem xét")}
                    </Link>
                  </div>
                )
              )}
            </td>
          </>
        )}
      />
      {adding && <StockRequest kind={kind} close={() => setAdding(false)} />}
    </>
  )
}

function Movements() {
  const { w, t, date } = useApp()
  const query = useSearchParams()
  const [lot, setLot] = useState(query.get("lot") ?? "")
  return (
    <Grid
      rows={w.movements.filter((m) => !lot || lot === m.lotId)}
      filters={
        <select aria-label={t("Lot", "Lô")} value={lot} onChange={(e) => setLot(e.target.value)}>
          <option value="">{t("All lots", "Tất cả lô")}</option>
          {w.lots.map((l) => (
            <option key={l.id} value={l.id}>
              {l.lot} · {l.id}
            </option>
          ))}
        </select>
      }
      search={(m) => [m.id, m.reason, m.lotId, w.lots.find((l) => l.id === m.lotId)?.sku].join(" ")}
      heads={[
        t("Movement", "Giao dịch"),
        t("Lot", "Lô"),
        "SKU",
        t("Warehouse", "Kho"),
        t("Units", "Đơn vị"),
        t("Source / reason", "Nguồn / lý do"),
        t("Actor", "Người thực hiện"),
      ]}
      render={(m) => {
        const lot = w.lots.find((l) => l.id === m.lotId)
        return (
          <>
            <td>
              {m.id}
              <div className="small muted">{date(m.created)}</div>
            </td>
            <td>
              {lot?.lot} · {m.lotId}
            </td>
            <td>{lot?.sku}</td>
            <td>{lot && nameOf(w.warehouses, lot.warehouse)}</td>
            <td className="numeric">
              <Badge tone={m.delta > 0 ? "success" : "warning"}>
                {m.delta > 0 ? "+" : ""}
                {m.delta}
              </Badge>
            </td>
            <td>{m.reason}</td>
            <td>{nameOf(w.members, m.actor)}</td>
          </>
        )
      }}
    />
  )
}

function StockSummary({ detail }: { detail: boolean }) {
  const { w, t, date, locale } = useApp()
  const params = useSearchParams()
  const [warehouse, setWarehouse] = useState(params.get("warehouse") ?? "")
  const [filter, setFilter] = useState("")
  const [days, setDays] = useState(30)
  const [low, setLow] = useState(100)
  const [sku, setSku] = useState(params.get("sku") ?? "")
  const labels = {
    all: t("All stock", "Tất cả"),
    available: t("Available", "Khả dụng"),
    held: t("Quarantined", "Cách ly"),
    near: t("Near expiry", "Sắp hết hạn"),
    expired: t("Expired", "Hết hạn"),
    low: t("Low stock", "Tồn thấp"),
  }
  const revision = sku ? params.get("revision") : null
  const groupKey = (l: Lot) => [l.sku, l.skuVersion, l.warehouse].join("@")
  const base = w.lots
    .filter(
      (l) =>
        (!warehouse || l.warehouse === warehouse) &&
        (!sku || l.sku === sku) &&
        (!revision || String(l.skuVersion) === revision),
    )
    .sort((a, b) => a.expiry.localeCompare(b.expiry))
  const groups = new Map<string, { id: string; warehouse: string; sku: string; lots: Lot[] }>()
  for (const lot of base) {
    const id = groupKey(lot)
    const group = groups.get(id) ?? { id, warehouse: lot.warehouse, sku: lot.sku, lots: [] }
    group.lots.push(lot)
    groups.set(id, group)
  }
  const total = (lots: Lot[], get: (l: Lot) => number) => lots.reduce((n, l) => n + get(l), 0)
  const near = (l: Lot) => l.expiry > today() && l.expiry <= today(days)
  function matches(l: Lot) {
    if (filter === "available") return available(l) > 0
    if (filter === "held") return l.condition === "QUARANTINED"
    if (filter === "near") return near(l)
    if (filter === "expired") return l.expiry <= today()
    if (filter === "low") return total(groups.get(groupKey(l))?.lots ?? [], available) < low
    return true
  }
  const filters = (
    <>
      <select
        aria-label={t("Warehouse", "Kho")}
        value={warehouse}
        onChange={(e) => setWarehouse(e.target.value)}
      >
        <option value="">{t("All warehouses", "Tất cả kho")}</option>
        {w.warehouses.map((h) => (
          <option key={h.id} value={h.id}>
            {h.name}
          </option>
        ))}
      </select>
      {sku && (
        <Button variant="outline" onClick={() => setSku("")}>
          {sku} ×
        </Button>
      )}
      <select
        aria-label={t("Filter stock", "Lọc tồn kho")}
        value={filter}
        onChange={(e) => setFilter(e.target.value)}
      >
        {Object.entries(labels).map(([value, label]) => (
          <option key={value} value={value === "all" ? "" : value}>
            {label}
          </option>
        ))}
      </select>
      <label className="row small">
        {labels.near}
        <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
          {[30, 60, 90].map((d) => (
            <option key={d} value={d}>
              {d} {t("days", "ngày")}
            </option>
          ))}
        </select>
      </label>
      {(!detail || filter === "low") && (
        <label className="row small">
          {labels.low} &lt;{" "}
          <input
            className="buy-qty"
            type="number"
            min={0}
            value={low}
            onChange={(e) => setLow(Math.max(0, Number(e.target.value)))}
          />
        </label>
      )}
    </>
  )
  return (
    <>
      <div className="buy-metrics">
        {[
          [t("On hand · units", "Tồn thực tế · đơn vị"), total(base, (l) => l.units)],
          [t("Available · units", "Khả dụng · đơn vị"), total(base, available)],
          [
            t("Quarantined · units", "Cách ly · đơn vị"),
            total(base, (l) => (l.condition === "QUARANTINED" ? l.units : 0)),
          ],
          [labels.near + " · " + days + " " + t("days", "ngày"), total(base, (l) => (near(l) ? l.units : 0))],
        ].map(([label, value]) => (
          <div className="panel" key={label}>
            <span className="muted small">{label}</span>
            <strong>{base.length ? value.toLocaleString(locale) : "—"}</strong>
          </div>
        ))}
      </div>
      {detail ? (
        <Grid
          rows={base.filter(matches)}
          filters={filters}
          placeholder={t("Search SKU or lot", "Tìm SKU hoặc lô")}
          search={(l) => [l.sku, l.lot, l.id, productAt(w, l.sku, l.skuVersion)?.name].join(" ")}
          heads={[
            t("Lot", "Lô"),
            "SKU",
            t("Warehouse", "Kho"),
            t("Expiry", "Hạn dùng"),
            t("Condition", "Tình trạng"),
            t("On hand", "Thực tế"),
            labels.available,
          ]}
          render={(l) => (
            <>
              <td>
                <Link className="link" href={"/inventory/movements?lot=" + l.id}>
                  {l.lot}
                </Link>
                <div className="small muted">{l.id}</div>
              </td>
              <td>
                <Sku id={l.sku} version={l.skuVersion} />
              </td>
              <td>{nameOf(w.warehouses, l.warehouse)}</td>
              <td>
                {date(l.expiry)}
                <div>
                  {l.expiry <= today() ? (
                    <Status value="EXPIRED" />
                  ) : (
                    near(l) && <Badge tone="warning">{labels.near}</Badge>
                  )}
                </div>
              </td>
              <td>
                <Status value={l.condition} />
              </td>
              <td>{l.units}</td>
              <td>{available(l)}</td>
            </>
          )}
        />
      ) : (
        <Grid
          rows={[...groups.values()].filter((g) => g.lots.some(matches))}
          filters={filters}
          placeholder={t("Search SKU", "Tìm SKU")}
          search={(g) => g.sku + " " + (productAt(w, g.sku, g.lots[0].skuVersion)?.name ?? "")}
          heads={[
            "SKU",
            t("Warehouse", "Kho"),
            t("On hand", "Thực tế"),
            labels.available,
            t("Earliest expiry", "Hạn gần nhất"),
            t("Lots", "Lô"),
          ]}
          render={(g) => {
            const count = total(g.lots, available)
            return (
              <>
                <td>
                  <Sku id={g.sku} version={g.lots[0].skuVersion} />
                </td>
                <td>{nameOf(w.warehouses, g.warehouse)}</td>
                <td>{total(g.lots, (l) => l.units)}</td>
                <td>
                  {count} {count < low && <Badge tone="warning">{labels.low}</Badge>}
                </td>
                <td>{date(g.lots[0].expiry)}</td>
                <td>
                  <Link
                    className="link"
                    href={
                      "/inventory/lots?sku=" +
                      g.sku +
                      "&warehouse=" +
                      g.warehouse +
                      (g.lots[0].skuVersion ? "&revision=" + g.lots[0].skuVersion : "")
                    }
                  >
                    {g.lots.length} {t("lots", "lô")}
                  </Link>
                </td>
              </>
            )
          }}
        />
      )}
    </>
  )
}
export function Inventory({ page = "" }: { page?: string }) {
  const { t, go } = useApp()
  const items = [
    { value: "", label: t("Summary", "Tổng quan") },
    { value: "lots", label: t("Lots", "Lô hàng") },
    { value: "movements", label: t("Movements", "Biến động") },
    { value: "adjustments", label: t("Adjustments", "Điều chỉnh") },
    { value: "returns", label: t("Returns", "Trả hàng") },
  ]
  return (
    <>
      <PageHeader
        title={t("Inventory", "Tồn kho")}
        subtitle={t(
          "Quantities are in base units. Available stock excludes expired and quarantined lots.",
          "Số lượng theo đơn vị cơ sở. Tồn khả dụng loại trừ hàng hết hạn và cách ly.",
        )}
      />
      <Tabs items={items} value={page} onChange={(v) => go("/inventory" + (v ? "/" + v : ""))} />
      {page === "lots" || !page ? (
        <StockSummary detail={!!page} />
      ) : page === "movements" ? (
        <Movements />
      ) : page === "adjustments" || page === "returns" ? (
        <StockList kind={page} />
      ) : (
        <Missing />
      )}
    </>
  )
}
