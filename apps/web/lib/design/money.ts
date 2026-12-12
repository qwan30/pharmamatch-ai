const formats = {
  vi: new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }),
  en: new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }),
}
export function formatVnd(value: bigint | number | string, locale: "en" | "vi") {
  if (typeof value === "number" && !Number.isSafeInteger(value)) throw new RangeError("Unsafe amount")
  if (typeof value === "string" && !/^-?(0|[1-9]\d*)$/.test(value)) throw new RangeError("Invalid amount")
  return formats[locale].format(BigInt(value)) + " ₫"
}
