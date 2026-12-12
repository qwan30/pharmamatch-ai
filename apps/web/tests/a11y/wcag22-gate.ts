import { expect, type Page } from "@playwright/test"
import AxeBuilder from "@axe-core/playwright"

export async function assertWcag22AA(page: Page, label: string) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze()
  expect
    .soft(
      violations.map((v) => [v.id, v.nodes.map((n) => n.target), v.nodes[0].failureSummary]),
      label,
    )
    .toEqual([])
}
