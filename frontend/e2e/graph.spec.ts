import { expect, test, type Page } from '@playwright/test'

test.skip(process.env.RUN_LIVE_V2 !== '1', 'Real local V2 graph required')
const widths = [360, 390, 768, 1024, 1440, 1920]
const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })

async function openGraph(page: Page) {
  await page.goto('/knowledge-graph')
  await expect(page.locator('.cy canvas').first()).toBeVisible()
  await expect(page.getByText(/Displayed subgraph/)).toBeVisible()
}

async function checkBounds(page: Page) {
  const width = page.viewportSize()!.width
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  const canvas = await page.locator('.cy').boundingBox()
  const panel = await page.locator('.graph-main').boundingBox()
  expect(canvas!.width).toBeGreaterThan(panel!.width - 30)
  expect(canvas!.height).toBeGreaterThan(280)
  const toolbar = await page.locator('.zoom').boundingBox()
  expect(toolbar!.x).toBeGreaterThanOrEqual(0)
  expect(toolbar!.x + toolbar!.width).toBeLessThanOrEqual(width)
  expect(toolbar!.y + toolbar!.height).toBeLessThanOrEqual(page.viewportSize()!.height)
}

test('native fullscreen preserves the graph, selection, filters and camera', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  page.on('console', (msg) => {
    if (msg.type() === 'error') errors.push(msg.text())
  })
  let requests = 0
  page.on('request', (request) => {
    if (new URL(request.url()).pathname === '/api/graph') requests++
  })
  await openGraph(page)
  await page.screenshot({ path: 'screenshots/graph-final-normal.png' })
  const canvas = page.locator('.cy')
  const initialWidth = (await canvas.boundingBox())!.width
  await button(page, 'Hide details').click()
  await expect.poll(async () => (await canvas.boundingBox())!.width).toBeGreaterThan(initialWidth)
  await page.screenshot({ path: 'screenshots/graph-final-wide.png' })
  await button(page, 'Full Screen').click()
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(true)
  await page.screenshot({ path: 'screenshots/graph-final-overview-full.png' })
  await page.keyboard.press('Escape')
  await expect(button(page, 'Full Screen')).toBeVisible()
  await button(page, 'Show details').click()
  await page.getByRole('textbox', { name: 'SKU', exact: true }).fill('4098-9791')
  await button(page, 'Search').click()
  await page.getByLabel('Relationship type').selectOption('SUPPORTS_RELAY')
  const edge = page
    .locator('.records button')
    .filter({ hasText: '2098-9737' })
    .filter({ hasText: 'supports relay' })
  await edge.click()
  await expect(edge).toHaveAttribute('aria-pressed', 'true')
  await page.screenshot({ path: 'screenshots/graph-final-details.png' })
  await button(page, 'Hide details').click()
  await page.screenshot({ path: 'screenshots/graph-final-collapsed.png' })
  await button(page, 'Zoom in').click()
  await page.mouse.move(0, 0)
  const before = await canvas.screenshot({ mask: [page.locator('.zoom')] })
  const count = requests
  await button(page, 'Full Screen').click()
  await expect
    .poll(() =>
      page.evaluate(() => document.fullscreenElement?.classList.contains('graph-workspace')),
    )
    .toBe(true)
  await expect(page.locator('header')).toBeHidden()
  await expect(page.locator('.sidebar')).toBeHidden()
  await checkBounds(page)
  await page.screenshot({ path: 'screenshots/graph-final-fullscreen.png' })
  await button(page, 'Zoom out').click()
  await button(page, 'Fit graph').click()
  await button(page, 'Reset layout').click()
  await button(page, 'Show details').click()
  await expect(edge).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByText('Supporting evidence')).toBeVisible()
  await button(page, 'Exit Full Screen').click()
  await expect.poll(() => page.evaluate(() => document.fullscreenElement)).toBeNull()
  await expect(page.locator('header')).toBeVisible()
  await expect(page.getByLabel('Relationship type')).toHaveValue('SUPPORTS_RELAY')
  await expect(page.getByRole('textbox', { name: 'SKU', exact: true })).toHaveValue('4098-9791')
  await page.mouse.move(0, 0)
  await expect
    .poll(async () => (await canvas.screenshot({ mask: [page.locator('.zoom')] })).equals(before))
    .toBe(true)
  expect(requests).toBe(count)
  await button(page, 'Show details').click()
  await expect(edge).toHaveAttribute('aria-pressed', 'true')
  await button(page, 'Dark mode').click()
  await expect(page.locator('html')).toHaveClass('dark')
  await page.screenshot({ path: 'screenshots/graph-final-dark.png' })
  await button(page, 'Full Screen').click()
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(true)
  await page.evaluate(() => document.exitFullscreen())
  await expect(button(page, 'Full Screen')).toBeVisible()
  await page.locator('.graph-details .citation').first().click()
  await expect(page).toHaveURL(/documents\?evidence=/)
  await expect(page.locator('.pdf canvas')).toBeVisible()
  expect(errors).toEqual([])
})

test('viewport fallback works at all six widths with Escape and keyboard controls', async ({
  page,
}) => {
  test.setTimeout(90000)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.addInitScript(() => {
    Object.defineProperty(Element.prototype, 'requestFullscreen', { value: undefined })
  })
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 })
    await openGraph(page)
    await checkBounds(page)
    const full = button(page, 'Full Screen')
    await full.focus()
    await page.keyboard.press('Enter')
    await expect(button(page, 'Exit Full Screen')).toBeVisible()
    await expect(page.locator('.graph-workspace')).toHaveClass(/expanded/)
    await checkBounds(page)
    expect((await page.locator('.cy').boundingBox())!.width).toBeGreaterThan(width - 55)
    await page.keyboard.press('Escape')
    await expect(full).toBeVisible()
    await expect(page.locator('header')).toBeVisible()
    await checkBounds(page)
  }
})

test('mobile touch opens details and exits the expanded graph', async ({ browser }) => {
  const page = await browser.newPage({ hasTouch: true, viewport: { width: 390, height: 844 } })
  try {
    await openGraph(page)
    await page.getByRole('textbox', { name: 'SKU', exact: true }).fill('4098-9734')
    await button(page, 'Search').tap()
    await expect(page.getByText(/14 nodes/)).toBeVisible()
    await page.screenshot({ path: 'screenshots/graph-final-mobile.png' })
    await button(page, 'Full Screen').tap()
    await expect(button(page, 'Exit Full Screen')).toBeVisible()
    await checkBounds(page)
    await page.screenshot({ path: 'screenshots/graph-final-mobile-full.png' })
    await button(page, 'Show details').tap()
    await page.locator('.records button').first().tap()
    await expect(page.getByText('Supporting evidence')).toBeVisible()
    await button(page, 'Exit Full Screen').tap()
    await expect(button(page, 'Full Screen')).toBeVisible()
  } finally {
    await page.close()
  }
})
