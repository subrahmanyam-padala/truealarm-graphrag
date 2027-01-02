import { test, expect } from '@playwright/test'
import { existsSync, readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import type { Answer } from '../src/api/client'
test.skip(process.env.RUN_LIVE_QA !== '1', 'Opt in to Gemini generation')
test('live QA and source navigation', async ({ page }) => {
  test.setTimeout(300000)
  const questions = [
    'Which supervised relay is supported by 4098-9791?',
    'Which relays are reachable through compatible bases for heat sensor 4098-9734?',
    'Compare the power supply requirements of 4098-9791 with 2098-9737 and 4098-9780 with 4098-9860.',
    'Which communication protocol and control units support 4098-9734?',
    'What is the price of 4098-9714?',
    'Do 2098-9739 and 2098-9737 refer to the same relay?',
  ]
  const file = 'screenshots/qa-results.json'
  mkdirSync('screenshots', { recursive: true })
  const saved: Record<string, Answer> = existsSync(file)
    ? JSON.parse(readFileSync(file, 'utf8'))
    : {}
  await page.goto('/assistant')
  await expect(page.getByText('Online', { exact: true }).first()).toBeVisible()
  for (const [index, q] of questions.entries()) {
    if (saved[q]) console.log('Replaying saved response', index + 1)
    if (saved[q])
      await page.route('**/api/ask', (route) => route.fulfill({ json: saved[q] }), { times: 1 })
    const input = page.getByRole('textbox', { name: 'Question' })
    await input.fill(q)
    const pending = page.waitForResponse((res) => res.url().endsWith('/api/ask'), {
      timeout: 150000,
    })
    await input.press('Enter')
    const response = await pending
    const body = await response.json()
    saved[q] = body
    writeFileSync(file, JSON.stringify(saved, null, 2))
    console.log(
      index + 1,
      response.status(),
      body.status,
      body.error_code || body.detail || '',
      body.citations?.length,
    )
    if (!response.ok()) {
      await expect(page.getByText('Retry')).toBeVisible()
      if (body.error_code !== 'claim_validation_failed') break
      await page.getByText('New chat').click()
      continue
    }
    const card = page.locator('.answer').last()
    await expect(card.locator('.answer-text')).toHaveText(body.answer)
    await expect(card.locator(':scope > .citations .citation')).toHaveCount(body.citations.length)
    await expect(card.locator('.path')).toHaveCount(body.graph_paths.length)
    for (const [i, c] of body.citations.entries()) {
      const location = [
        'Page ' + c.page_number,
        c.table_number && 'Table ' + c.table_number,
        c.row_index && 'Row ' + c.row_index,
      ]
        .filter(Boolean)
        .join(' · ')
      await expect(card.locator(':scope > .citations .citation').nth(i)).toHaveText(location)
    }
    if (index === 1) {
      await expect(card.locator('.answer-text')).toContainText('IDNet')
      await expect(card.locator('.path')).toHaveCount(6)
    }
    if (index === 2) {
      await expect(card.locator('.answer-text')).toContainText('24 VDC')
      await expect(card.locator('.answer-text')).toContainText(/communications/i)
    }
    if (index === 3)
      for (const id of ['IDNet', '4100ES', '4010ES', '4007ES'])
        await expect(card.locator('.answer-text')).toContainText(id)
    if (index === 4) await expect(card.getByText('Insufficient evidence')).toBeVisible()
    if (index === 5) await expect(card.getByText('Ambiguous identifiers')).toBeVisible()
    await expect(card).toBeVisible()
    await card.screenshot({ path: 'screenshots/answer-' + (index + 1) + '.png' })
    if (index === 0) {
      await card
        .getByRole('link', { name: /Page 4/ })
        .first()
        .click()
      await expect(page.getByText('Page 4 of 6')).toBeVisible()
      await expect(page.locator('.pdf canvas')).toBeVisible()
      await page.getByLabel('Next page').click()
      await expect(page.getByText('Page 5 of 6')).toBeVisible()
      await page.screenshot({ path: 'screenshots/citation.png' })
      await page.getByRole('link', { name: 'AI Assistant' }).click()
      await expect(card.locator('.answer-text')).toHaveText(body.answer)
      await expect(page.getByRole('textbox', { name: 'Question' })).toBeVisible()
    }
    if (index < 3 || index === 4) await page.waitForTimeout(5000)
  }
  expect(questions.map((q) => saved[q]?.status)).toEqual([
    'answered',
    'answered',
    'answered',
    'answered',
    'insufficient_evidence',
    'ambiguous',
  ])
})
