"use client"
import { createContext, useContext } from "react"
import type { Workspace, Member, Role, Result, Session } from "./model"
export type Translate = (en: string, vi: string) => string
export type App = {
  path: string
  w: Workspace
  actor: Member
  session: Session
  t: Translate
  locale: "en" | "vi"
  money: (value: number) => string
  date: (iso: string) => string
  go: (path: string) => void
  act: (action: string, payload: unknown) => Promise<Result | null>
  pending: boolean
  can: (...roles: Role[]) => boolean
  notify: (message: string) => void
  setLocale: (locale: "en" | "vi") => void
  switchTenant: (tenant: string) => Promise<void>
  logout: () => Promise<void>
  reload: () => void
}
export const AppContext = createContext<App | null>(null)
export function useApp() {
  const context = useContext(AppContext)
  if (!context) throw new Error("AppContext required")
  return context
}
