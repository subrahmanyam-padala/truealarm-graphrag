import { test, expect } from '@playwright/test'
import { fixture } from '../src/tests/fixtures'
test.beforeEach(async ({ page }) => {
  await page.route('**/api/**', async (route) => {
    const url = route.request().url()
    if (!new URL(url).pathname.startsWith('/api/')) return route.continue()
    if (url.endsWith('/pdf')) return route.fulfill({ status: 404 })
    await route.fulfill({ json: fixture(url) })
  })
})
test('mocked assistant, citation link and theme', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveURL(/assistant/)
  await page.getByRole('button', { name: 'Dark mode' }).click()
  await page.reload()
  await expect(page.locator('html')).toHaveClass('dark')
  await page.getByRole('textbox', { name: 'Question' }).fill('Test')
  await page.getByRole('textbox', { name: 'Question' }).press('Enter')
  await expect(page.getByText('Fixture answer')).toBeVisible()
  await page.getByRole('link', { name: 'Page 1 · Table 2 · Row 3' }).first().click()
  await expect(page.getByText('Fixture evidence').first()).toBeVisible()
  await expect(page.getByText('PDF unavailable.', { exact: false })).toBeVisible()
})
test('mocked graph, lab and overview', async ({ page }) => {
  await page.goto('/knowledge-graph')
  await page.getByText('A · Base').click()
  await expect(page.getByText('Supporting evidence')).toBeVisible()
  await page.getByRole('link', { name: 'Retrieval Lab' }).click()
  await page.getByRole('textbox', { name: 'Question' }).fill('Test')
  await page.getByText('Compare all four').click()
  await expect(page.locator('.results button')).toHaveCount(4)
  await page.getByRole('link', { name: 'System Overview' }).click()
  await expect(page.getByText('No saved benchmark available.')).toBeVisible({ timeout: 15000 })
})
test('mobile navigation and outage', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 })
  await page.route('**/api/health', (route) => route.abort())
  await page.goto('/')
  await expect(page.getByText('Backend unavailable.', { exact: false })).toBeVisible()
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('link', { name: 'Document Explorer' }).click()
  await expect(page.getByRole('heading', { name: 'Document Explorer' })).toBeVisible()
})
for (const width of [360, 390, 768, 1024, 1440, 1920])
  test('responsive layout ' + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 })
    for (const route of [
      'assistant',
      'knowledge-graph',
      'retrieval-lab',
      'documents',
      'overview',
    ]) {
      await page.goto('/' + route)
      await expect(page.locator('main')).toBeVisible()
      await expect(
        page.locator('main .title,main .welcome').filter({ visible: true }),
      ).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
        width,
      )
    }
  })
