import { chromium } from 'playwright'
import { writeFile } from 'node:fs/promises'
import { performance } from 'node:perf_hooks'

const browser = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const pageErrors = [], failedApi = [], timings = {}
page.on('pageerror', error => pageErrors.push(error.message))
page.on('response', response => { if (response.url().startsWith('http://127.0.0.1:8000/') && response.status() >= 400) failedApi.push(`${response.status()} ${response.url()}`) })
async function measure(name, action, ready) {
  const start = performance.now()
  await action()
  await ready()
  timings[name] = Math.round((performance.now() - start) * 1000) / 1000
}
try {
  await measure('initial_dashboard_ms', () => page.goto('http://127.0.0.1:5173/', { waitUntil: 'domcontentloaded' }), async () => {
    await page.getByText('Flood intelligence overview').waitFor()
    await page.locator('.maplibregl-canvas').waitFor()
    await page.waitForFunction(() => Number(document.querySelector('.map-shell')?.getAttribute('data-loaded-layers')) >= 5, undefined, { timeout: 20000 })
    await page.waitForFunction(() => Number(document.querySelector('.map-shell')?.getAttribute('data-rendered-features')) > 0, undefined, { timeout: 20000 })
  })
  await page.getByRole('button', { name: 'Satellite Intelligence' }).first().click()
  await measure('raster_switch_ms', () => Promise.all([
    page.waitForResponse(response => response.url().endsWith('/dashboard/rasters/satellite_vv.png') && response.status() === 200, { timeout: 20000 }),
    page.getByLabel('Satellite raster').selectOption('satellite_vv')]), async () => {})
  await page.getByRole('button', { name: 'Emergency Routing' }).first().click()
  await measure('route_interaction_ms', () => page.getByRole('button', { name: 'Calculate candidate route' }).click(),
    () => page.getByText('cautious candidate route').waitFor({ timeout: 20000 }))
  await page.getByRole('button', { name: 'Rescue Optimization' }).first().click()
  await measure('scenario_switch_ms', () => page.getByLabel('Saved scenario').selectOption('limited_resources'),
    () => page.waitForFunction(() => [...document.querySelectorAll('.key-value')].some(element => element.textContent?.includes('Unmet demand units') && element.textContent?.includes('5'))))
  await page.getByRole('button', { name: 'Flood Simulation' }).first().click()
  await page.locator('.heat-grid > div').first().waitFor()
  await measure('timeline_seek_ms', () => page.getByLabel('Simulation timestep').fill('2'),
    () => page.getByText('STEP 3 / 7').waitFor())
  await measure('playback_advance_ms', () => page.locator('.playback button').click(),
    () => page.getByText('STEP 4 / 7').waitFor({ timeout: 6000 }))
  await page.locator('.playback button').click()
  await page.getByRole('button', { name: 'AI Commander' }).first().click()
  await page.route('**/commander/chat', async route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ answer: 'Recorded test answer', conversation_id: 'b'.repeat(32), tool_calls: [], evidence: [{source_id: 'test-fixture', classification: 'ai_detected'}], warnings: ['Exploratory model output.'], status: 'completed' }) }))
  await page.getByLabel('Ask FloodTwin').fill('Test only')
  await measure('mock_chat_ui_ms', () => page.getByRole('button', { name: 'SEND' }).click(),
    () => page.getByText('Recorded test answer').waitFor())
  await page.unroute('**/commander/chat')
  await page.route('**/commander/chat', async route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({detail:'Model unavailable'}) }))
  await page.getByLabel('Ask FloodTwin').fill('Test error')
  await measure('mock_chat_error_ui_ms', () => page.getByRole('button', { name: 'SEND' }).click(),
    () => page.getByText('Model unavailable').waitFor())
  const mobile = await browser.newPage({ viewport: {width:390, height:844} })
  await mobile.goto('http://127.0.0.1:5173/', {waitUntil:'domcontentloaded'})
  await measure('mobile_navigation_ms', async () => { await mobile.locator('.mobile-trigger').click(); await mobile.getByRole('button', {name:'Satellite Intelligence'}).first().click() },
    () => mobile.getByText('Radiance v2 detection').waitFor())
  await mobile.close()
  const result = {status: pageErrors.length || failedApi.filter(item => !item.includes('/commander/chat')).length ? 'FAIL':'PASS',
    runtime:'headless Microsoft Edge', timings_ms:timings, map_rendered:await page.locator('.maplibregl-canvas').count() === 1,
    raster_switch:true, timeline_playback:true, chat:'mocked UI success/error; no live API call', page_errors:pageErrors,
    failed_api:failedApi, expected_mock_503:'/commander/chat'}
  await writeFile(process.env.FLOODTWIN_PERF_OUTPUT || '../results/module12/dashboard_performance.json', JSON.stringify(result,null,2)+'\n')
  console.log(JSON.stringify(result))
  if (result.status !== 'PASS') process.exitCode = 1
} finally { await browser.close() }
