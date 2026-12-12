"use client"
import { useRef, type ReactNode, type ComponentProps } from "react"
import { Slot } from "@radix-ui/react-slot"
import * as Dialog from "@radix-ui/react-dialog"
import { cva, type VariantProps } from "class-variance-authority"
import { Search as SearchIcon, X, Inbox } from "lucide-react"
import { cn } from "@/lib/utils"
import { useApp } from "@/lib/app"
import { statuses } from "@/lib/labels"

const buttonVariants = cva(
  "btn inline-flex shrink-0 items-center justify-center gap-2 font-medium transition-colors disabled:pointer-events-none",
  {
    variants: {
      variant: {
        primary: "btn-primary",
        outline: "btn-outline",
        ghost: "btn-ghost",
        danger: "btn-danger",
        approve: "btn-approve",
        destructive: "btn-destructive",
      },
      size: { sm: "btn-sm", icon: "btn-icon", default: "btn-default" },
    },
    defaultVariants: { variant: "primary", size: "default" },
  },
)
export function Button({
  variant,
  size,
  className,
  asChild,
  type,
  ...props
}: ComponentProps<"button"> & VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Tag = asChild ? Slot : "button"
  return (
    <Tag
      type={asChild ? undefined : (type ?? "button")}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  )
}

export function PageHeader({
  title,
  subtitle,
  children,
}: {
  title: string
  subtitle?: ReactNode
  children?: ReactNode
}) {
  return (
    <div className="page-heading between">
      <div>
        <h1>{title}</h1>
        {subtitle && <div className="muted subtitle">{subtitle}</div>}
      </div>
      {children && <div className="row">{children}</div>}
    </div>
  )
}
type Tone = "neutral" | "success" | "warning" | "danger" | "info" | "ai" | "priority"
export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={"badge " + tone}>{children}</span>
}
export function Status({ value }: { value: string }) {
  const { t } = useApp()
  const label = statuses[value]
  return (
    <Badge tone={label?.[2] ?? "neutral"}>{label ? t(label[0], label[1]) : value.replaceAll("_", " ")}</Badge>
  )
}
export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  wide,
}: {
  open: boolean
  onClose: () => void
  title: string
  description?: ReactNode
  children: ReactNode
  footer?: ReactNode
  wide?: boolean
}) {
  const { t } = useApp()
  const trigger = useRef<HTMLElement | null>(null)
  return (
    <Dialog.Root
      open={open}
      onOpenChange={(v) => {
        if (!v) onClose()
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="backdrop" />
        <Dialog.Content
          className={cn("dialog", wide && "wide")}
          {...(!description ? { "aria-describedby": undefined } : {})}
          onOpenAutoFocus={() => {
            trigger.current = document.activeElement as HTMLElement
          }}
          onCloseAutoFocus={(event) => {
            event.preventDefault()
            trigger.current?.focus()
          }}
        >
          <div className="dialog-head between">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label={t("Close", "Đóng")}>
                <X />
              </Button>
            </Dialog.Close>
          </div>
          {description && (
            <Dialog.Description asChild>
              <div className="dialog-description muted">{description}</div>
            </Dialog.Description>
          )}
          <div className="dialog-body">{children}</div>
          {footer && <div className="dialog-footer actions">{footer}</div>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
export function Empty({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children?: ReactNode
}) {
  return (
    <div className="panel empty">
      <Inbox size={28} aria-hidden="true" />
      <h3>{title}</h3>
      {description && <p className="muted">{description}</p>}
      {children}
    </div>
  )
}
export function Search({
  value,
  onChange,
  placeholder,
}: {
  value: string
  onChange: (value: string) => void
  placeholder: string
}) {
  const { t } = useApp()
  return (
    <div className="search-control">
      <SearchIcon size={17} />
      <input
        type="text"
        inputMode="search"
        aria-label={placeholder}
        placeholder={placeholder}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {value && (
        <button type="button" aria-label={t("Clear search", "Xóa tìm kiếm")} onClick={() => onChange("")}>
          <X size={16} />
        </button>
      )}
    </div>
  )
}
export function Tabs({
  items,
  value,
  onChange,
}: {
  items: { value: string; label: string; count?: number }[]
  value: string
  onChange: (value: string) => void
}) {
  const { t } = useApp()
  return (
    <div role="group" aria-label={t("Views", "Chế độ xem")} className="pills">
      {items.map((i) => (
        <button key={i.value} type="button" aria-pressed={value === i.value} onClick={() => onChange(i.value)}>
          {i.label}
          {i.count !== undefined && <span> ({i.count})</span>}
        </button>
      ))}
    </div>
  )
}
