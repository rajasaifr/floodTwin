import { chromium } from 'playwright'
import assert from 'node:assert/strict'
import { writeFile } from 'node:fs/promises'
const browser = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const errors = []
const failedApi = []
page.on('pageerror', error => errors.push(error.message))
page.on('response', response => { if (response.url().startsWith('http://127.0.0.1:8000/') && response.status() >= 400 && !response.url().endsWith('/commander/chat')) failedApi.push(`${response.status()} ${response.url()}`) })
await page.goto('http://127.0.0.1:5173/', { waitUntil: 'domcontentloaded' })
await page.getByText('Flood intelligence overview').waitFor()
await page.locator('.maplibregl-canvas').waitFor({ timeout: 15000 })
await page.getByText('0.475 km').first().waitFor()
await page.waitForFunction(() => Number(document.querySelector('.map-shell')?.getAttribute('data-loaded-layers')) >= 5, undefined, { timeout: 15000 })
await page.waitForFunction(() => Number(document.querySelector('.map-shell')?.getAttribute('data-rendered-features')) > 0, undefined, { timeout: 15000 })
assert.ok(await page.locator('.maplibregl-canvas').evaluate(canvas => canvas.getBoundingClientRect().height > 400))
await page.waitForTimeout(2500)
await page.screenshot({ path: '../results/module11/dashboard_overview.png', fullPage: true })
const check = { overview: true, map: await page.locator('.maplibregl-canvas').count() === 1 }
await page.getByRole('button', { name: 'Satellite Intelligence' }).first().click()
await page.getByText('Radiance v2 detection').waitFor()
check.satellite = await page.getByText('Local IoU / F1').count() === 1
await Promise.all([page.waitForResponse(response => response.url().endsWith('/dashboard/rasters/satellite_vv.png') && response.status() === 200), page.getByLabel('Satellite raster').selectOption('satellite_vv')])
check.radar = true
await page.getByLabel('Satellite raster').selectOption('satellite_probability')
await page.getByLabel('Mapped roads').check()
check.layerToggle = await page.getByLabel('Mapped roads').isChecked()
await page.getByRole('button', { name: 'Infrastructure Impact' }).first().click()
await page.getByText('0.475133').waitFor()
check.impact = true
await page.getByRole('button', { name: 'Emergency Routing' }).first().click()
await page.getByRole('button', { name: 'Calculate candidate route' }).click()
await page.getByText('cautious candidate route').waitFor({ timeout: 20000 })
check.route = await page.locator('.route-result').count() === 1
await page.getByLabel('Routing policy').selectOption('conservative')
await page.getByRole('button', { name: 'Calculate candidate route' }).click()
await page.getByText('conservative candidate route').waitFor({ timeout: 20000 })
check.policySelection = true
await page.getByRole('button', { name: 'Rescue Optimization' }).first().click()
await page.getByText('Weighted abstract demand served').waitFor({ timeout: 15000 })
check.optimization = await page.getByText('Unmet demand units').count() === 1
await page.getByLabel('Saved scenario').selectOption('limited_resources')
await page.waitForFunction(() => [...document.querySelectorAll('.key-value')].some(element => element.textContent?.includes('Unmet demand units') && element.textContent?.includes('5')))
check.limitedResources = await page.locator('.key-value').filter({ hasText: 'Unmet demand units' }).textContent().then(text => text?.includes('5'))
await page.getByRole('button', { name: 'Flood Simulation' }).first().click()
await page.getByText('Synthetic Technical Demonstration').waitFor({ timeout: 15000 })
await page.locator('.heat-grid > div').first().waitFor({ timeout: 15000 })
check.synthetic = await page.locator('.heat-grid > div').count() === 240
await page.getByLabel('Simulation timestep').fill('2')
await page.waitForFunction(() => document.querySelector('.synthetic-panel')?.getAttribute('data-frame-index') === '2')
check.timeline = await page.getByText('STEP 3 / 7').count() === 1
await page.locator('.playback button').click()
await page.getByText('STEP 4 / 7').waitFor({ timeout: 5000 })
await page.locator('.playback button').click()
check.playback = true
await page.getByLabel('View').selectOption('difference')
await page.waitForFunction(() => document.querySelector('.synthetic-panel')?.getAttribute('data-frame-kind') === 'difference')
check.barrier = await page.locator('.heat-grid > div').count() === 240
await page.getByRole('button', { name: 'AI Commander' }).first().click()
await page.getByText('Ask FloodTwin').waitFor()
check.commander = true
await page.route('**/commander/chat', async route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ answer: 'Test-only grounded answer.', conversation_id: 'a'.repeat(32), tool_calls: [{ name: 'analyze_flood_impact', status: 'completed' }], evidence: [{ source_id: 'test-fixture', classification: 'ai_detected' }], warnings: ['Exploratory model output.'], status: 'completed' }) }))
await page.getByLabel('Ask FloodTwin').fill('Which roads intersect detected water?')
await page.getByRole('button', { name: 'SEND' }).click()
await page.getByText('Test-only grounded answer.').waitFor()
check.chatEvidence = await page.getByText('test-fixture').count() === 1
await page.unroute('**/commander/chat')
await page.route('**/commander/chat', async route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Model unavailable' }) }))
await page.getByLabel('Ask FloodTwin').fill('Check another result')
await page.getByRole('button', { name: 'SEND' }).click()
await page.getByText('Model unavailable').waitFor()
check.chatError = true
const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } })
await mobile.goto('http://127.0.0.1:5173/', { waitUntil: 'domcontentloaded' })
await mobile.locator('.mobile-trigger').click()
check.mobileMenu = await mobile.locator('.sidebar.open').count() === 1
await mobile.getByRole('button', { name: 'Satellite Intelligence' }).first().click()
check.mobileNavigation = await mobile.getByText('Radiance v2 detection').count() === 1
await mobile.close()
check.pageErrors = errors
check.failedApi = failedApi
console.log(JSON.stringify(check))
await browser.close()
assert.ok(Object.entries(check).filter(([key]) => !['pageErrors', 'failedApi'].includes(key)).every(([, value]) => value === true))
assert.equal(errors.length, 0)
assert.equal(failedApi.length, 0)
await writeFile('../results/module11/browser_test_results.json', JSON.stringify({ status: 'PASS', checks: check, runtime: 'headless Microsoft Edge', chat: 'mocked UI success and error' }, null, 2) + '\n')


