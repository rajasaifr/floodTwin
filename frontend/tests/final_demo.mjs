import { chromium } from 'playwright'
import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { performance } from 'node:perf_hooks'

const base = process.env.FLOODTWIN_TEST_URL || 'http://127.0.0.1:8000'
const output = '../results/module13'
await mkdir(`${output}/demo_screenshots`, { recursive: true })
const browser = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const errors = [], failedApi = [], timing = {}, apiMs = {}
const pending = new Map()
page.on('pageerror', error => errors.push(error.message))
page.on('request', request => { if (request.url().includes('/dashboard/') || request.url().includes('/routing/') || request.url().includes('/optimization/')) pending.set(request, performance.now()) })
page.on('response', response => {
  const start = pending.get(response.request())
  if (start !== undefined) {
    const pathname = new URL(response.url()).pathname
    ;(apiMs[pathname] ??= []).push(Math.round((performance.now() - start) * 1000) / 1000)
    pending.delete(response.request())
  }
  if (response.status() >= 400 && response.url().startsWith('http://127.0.0.1:8000/') && !response.url().endsWith('/commander/chat')) failedApi.push(`${response.status()} ${response.url()}`)
})
async function timed(name, action, ready) {
  const start = performance.now(); await action(); await ready()
  timing[name] = Math.round((performance.now() - start) * 1000) / 1000
}
try {
  await timed('initial_dashboard_ms', () => page.goto(base, { waitUntil: 'domcontentloaded' }), async () => {
    await page.getByText('Flood intelligence overview').waitFor()
    await page.locator('.maplibregl-canvas').waitFor()
    await page.waitForFunction(() => Number(document.querySelector('.map-shell')?.getAttribute('data-loaded-layers')) >= 5, undefined, { timeout: 25000 })
    await page.waitForFunction(() => Number(document.querySelector('.map-shell')?.getAttribute('data-rendered-features')) > 0, undefined, { timeout: 25000 })
    assert.ok(await page.locator('.maplibregl-canvas').evaluate(canvas => canvas.getBoundingClientRect().height > 400))
  })
  const renderedFeatures = Number(await page.locator('.map-shell').getAttribute('data-rendered-features'))
  const canvasHeight = await page.locator('.maplibregl-canvas').evaluate(canvas => canvas.getBoundingClientRect().height)
  await page.screenshot({ path: `${output}/demo_screenshots/overview.png`, fullPage: true })
  await page.getByRole('button', { name: 'START GUIDED DEMO' }).click()
  assert.equal(await page.getByText('GUIDED DEMO · 1 / 7').count(), 1)
  await page.getByRole('button', { name: 'NEXT SCENE' }).click()
  await page.getByText('Radiance v2 detection').waitFor()
  await timed('raster_switch_ms', () => Promise.all([
    page.waitForResponse(r => r.url().endsWith('/dashboard/rasters/satellite_vv.png') && r.status() === 200),
    page.getByLabel('Satellite raster').selectOption('satellite_vv')]), async () => {})
  await page.getByLabel('UNOSAT 20 Aug').check()
  await page.getByLabel('Radar overlay opacity').fill('45')
  await page.getByRole('button', { name: 'NEXT SCENE' }).click()
  await page.getByText('0.475133').waitFor()
  await page.getByRole('button', { name: 'NEXT SCENE' }).click()
  await timed('route_interaction_ms', () => page.getByRole('button', { name: 'Calculate candidate route' }).click(),
    () => page.getByText('cautious candidate route').waitFor({ timeout: 20000 }))
  assert.equal(await page.locator('.route-result').count(), 1)
  await page.screenshot({ path: `${output}/demo_screenshots/routing.png`, fullPage: true })
  await page.getByLabel('Routing policy').selectOption('conservative')
  assert.equal(await page.locator('.route-result').count(), 0)
  await page.getByRole('button', { name: 'Calculate candidate route' }).click()
  await page.getByText('conservative candidate route').waitFor()
  await page.getByRole('button', { name: 'NEXT SCENE' }).click()
  await timed('scenario_switch_ms', () => page.getByLabel('Saved scenario').selectOption('limited_resources'),
    () => page.waitForFunction(() => [...document.querySelectorAll('.key-value')].some(e => e.textContent?.includes('Unmet demand units') && e.textContent?.includes('5'))))
  await page.getByRole('button', { name: 'NEXT SCENE' }).click()
  await page.getByText('Ask FloodTwin').waitFor()
  const conversations = []
  await page.route('**/commander/chat', async route => {
    const body = route.request().postDataJSON(); conversations.push(body.conversation_id)
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ answer: 'Grounded test answer', conversation_id: 'c'.repeat(32), tool_calls: [{ name: 'analyze_flood_impact', status: 'completed' }], evidence: [{ source_id: 'test-fixture', classification: 'ai_detected' }], warnings: ['Exploratory detection, not a verified road closure.'], status: 'completed' }) })
  })
  await page.getByLabel('Ask FloodTwin').fill('Which mapped roads intersect model-detected water?')
  await timed('mock_chat_ui_ms', () => page.getByRole('button', { name: 'SEND' }).click(), () => page.getByText('Grounded test answer').first().waitFor())
  await page.getByLabel('Ask FloodTwin').fill('What was the source?')
  await page.getByRole('button', { name: 'SEND' }).click()
  await page.waitForFunction(() => document.querySelectorAll('.message.assistant').length === 2)
  assert.equal(conversations[0], null)
  assert.equal(conversations[1], 'c'.repeat(32))
  assert.equal(await page.getByText('test-fixture').count(), 2)
  await page.unroute('**/commander/chat')
  await page.route('**/commander/chat', async route => route.fulfill({status:503, contentType:'application/json', body:JSON.stringify({detail:'Gemini unavailable'})}))
  await page.getByLabel('Ask FloodTwin').fill('Try during outage')
  await page.getByRole('button', { name: 'SEND' }).click()
  await page.getByText('Gemini unavailable').waitFor()
  await page.getByRole('button', { name: 'NEXT SCENE' }).click()
  await page.getByText('Synthetic Technical Demonstration').waitFor()
  await page.locator('.heat-grid > div').first().waitFor()
  assert.equal(await page.locator('.heat-grid > div').count(), 240)
  await page.getByLabel('Playback speed').selectOption('450')
  await timed('playback_advance_ms', () => page.getByRole('button', { name: 'Play simulation' }).click(), () => page.getByText('STEP 2 / 7').waitFor({ timeout: 5000 }))
  await page.getByRole('button', { name: 'Pause simulation' }).click()
  await page.getByLabel('View').selectOption('difference')
  await page.waitForFunction(() => document.querySelector('.synthetic-panel')?.getAttribute('data-frame-kind') === 'difference')
  await page.getByLabel('Simulation timestep').fill('6')
  await page.waitForFunction(() => document.querySelector('.synthetic-panel')?.getAttribute('data-frame-index') === '6')
  await page.locator('.heat-grid > div').first().waitFor()
  await page.screenshot({ path: `${output}/demo_screenshots/synthetic.png`, fullPage: true })
  const mobile = await browser.newPage({ viewport: { width: 390, height: 844 } })
  await mobile.goto(base, { waitUntil: 'domcontentloaded' })
  await mobile.locator('.mobile-trigger').click()
  await mobile.getByRole('button', { name: 'Satellite Intelligence' }).first().click()
  await mobile.getByText('Radiance v2 detection').waitFor()
  await mobile.locator('.sidebar.open').waitFor({ state: 'hidden' })
  await mobile.waitForTimeout(250)
  await mobile.screenshot({ path: `${output}/demo_screenshots/mobile.png`, fullPage: true })
  await mobile.close()
  const offlineMap = await browser.newPage({ viewport: { width: 1000, height: 720 } })
  await offlineMap.route('https://tile.openstreetmap.org/**', route => route.abort())
  await offlineMap.goto(base, { waitUntil: 'domcontentloaded' })
  await offlineMap.getByText('Online basemap unavailable; cached local overlays remain usable.').waitFor({ timeout: 15000 })
  await offlineMap.waitForFunction(() => Number(document.querySelector('.map-shell')?.getAttribute('data-rendered-features')) > 0, undefined, { timeout: 15000 })
  await offlineMap.close()
  const result = {status: errors.length || failedApi.length ? 'FAIL':'PASS', base_url:base, browser:'headless Microsoft Edge',
    timings_ms:timing, api_latencies_ms:apiMs, guided_scenes:7, mobile_navigation:true, real_map_layers:true,
    rendered_feature_count:renderedFeatures, canvas_height_px:canvasHeight,
    synthetic_separate:true, offline_basemap_fallback:true, chat:'mocked success, multi-turn continuity, and outage; no live Gemini request',
    page_errors:errors, unexpected_failed_api:failedApi}
  await writeFile(`${output}/browser_validation.json`, JSON.stringify(result,null,2)+'\n')
  console.log(JSON.stringify({status:result.status,timings_ms:timing,page_errors:errors,unexpected_failed_api:failedApi}))
  assert.equal(result.status,'PASS')
} finally { await browser.close() }
