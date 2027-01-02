import { test, expect } from '@playwright/test'
test.skip(process.env.RUN_LIVE_V2 !== '1', 'Real local V2 stack required')
test('live retrieval, sources, graph and metrics', async ({ page }) => {
  test.setTimeout(150000)
  const check = expect.configure({ timeout: 30000 })
  const errors: string[] = []
  page.on('response', (response) => {
    if (response.status() >= 400) {
      const path = new URL(response.url()).pathname
      errors.push(response.status() + ' ' + path)
    }
  })
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (message) => {
    if (message.type() === 'error') errors.push(message.text() + ' ' + message.location().url)
  })
  await page.setViewportSize({ width: 1440, height: 960 })
  await page.goto('/')
  await check(page.getByText('Online', { exact: true }).first()).toBeVisible()
  await page.screenshot({ path: 'screenshots/assistant.png' })
  await page.getByRole('link', { name: 'Knowledge Graph' }).click()
  await page.getByRole('textbox', { name: 'SKU', exact: true }).fill('4098-9791')
  await page.getByRole('button', { name: 'Search' }).click()
  await page.getByLabel('Relationship type').selectOption('SUPPORTS_RELAY')
  await page.locator('.records button').first().click()
  await check(page.getByText('Supporting evidence')).toBeVisible()
  const edge = page.locator('.records button').filter({ hasText: '\u2192' }).first()
  await edge.click()
  await check(edge).toHaveAttribute('aria-pressed', 'true')
  await page.getByLabel('Fit graph').click()
  await page.screenshot({ path: 'screenshots/graph.png' })
  await page.getByRole('link', { name: 'Retrieval Lab' }).click()
  await page
    .getByRole('textbox', { name: 'Question' })
    .fill('Which supervised relay is supported by 4098-9791?')
  await page.getByText('Compare all four').click()
  await check(page.locator('.results button').filter({ hasText: 'evidence records' })).toHaveCount(
    4,
  )
  await page.screenshot({ path: 'screenshots/lab.png' })
  await page.getByRole('link', { name: 'System Overview' }).click()
  await check(page.getByText('Historical retrieval benchmark')).toBeVisible()
  await check(page.locator('.recharts-surface').first()).toBeVisible()
  await page.screenshot({ path: 'screenshots/overview.png', fullPage: true })
  await page.getByRole('link', { name: 'Document Explorer' }).click()
  await page.getByLabel('Search evidence').fill('4098-9791')
  await page.getByLabel('Exact SKU').check()
  await page.locator('.records button').first().click()
  await check(page.locator('.pdf canvas')).toBeVisible()
  await page.getByLabel('Zoom in').click()
  await check(page.getByText('125%')).toBeVisible()
  await page.screenshot({ path: 'screenshots/documents.png' })
  await page.getByLabel('Dark mode').click()
  await page.getByRole('link', { name: 'AI Assistant' }).click()
  await page.screenshot({ path: 'screenshots/dark.png' })
  await page.setViewportSize({ width: 390, height: 870 })
  await page.screenshot({ path: 'screenshots/mobile.png', fullPage: true })
  expect(errors).toEqual([])
})
