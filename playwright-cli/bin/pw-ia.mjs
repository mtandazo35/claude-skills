#!/usr/bin/env node
// pw-ia — CLI de Playwright para que las IAs (Claude, Codex, Antigravity) revisen
// paginas: captura de pantalla (PC, tablet y telefono 390px), volcado de consola y
// errores JS, flujos con login (pasos en JSON, credenciales por variables de entorno)
// y control de calidad (qc) que corre un flujo en los tres tamanos.
import { chromium } from 'playwright'
import { parseArgs } from 'node:util'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve, join } from 'node:path'

// Tamanos de referencia. pc = escritorio, tablet = vertical, phone = movil 390px.
const VIEWPORTS = {
  pc: { width: 1440, height: 900, isMobile: false, scale: 1 },
  tablet: { width: 820, height: 1180, isMobile: true, scale: 2 },
  phone: { width: 390, height: 844, isMobile: true, scale: 2 },
}
// Alias aceptados para no pelear con el nombre.
const ALIASES = {
  desktop: 'pc', escritorio: 'pc', pc: 'pc',
  tablet: 'tablet', tableta: 'tablet',
  mobile: 'phone', movil: 'phone', telefono: 'phone', celular: 'phone', phone: 'phone',
}
// Orden del control de calidad: PC, tablet, telefono.
const QC_VIEWS = ['pc', 'tablet', 'phone']

function fail(msg) {
  console.error('pw-ia: ' + msg)
  process.exit(1)
}

function vpName(name) {
  if (!name) return 'pc'
  return ALIASES[String(name).toLowerCase()] ?? 'pc'
}

// interp sustituye ${VAR} por la variable de entorno: las credenciales nunca van en el archivo.
function interp(value) {
  if (typeof value !== 'string') return value
  return value.replace(/\$\{([A-Z0-9_]+)\}/g, (_, key) => process.env[key] ?? '')
}

function attachConsoleSink(page, lines) {
  page.on('console', (m) => lines.push(`[${m.type()}] ${m.text()}`))
  page.on('pageerror', (e) => lines.push(`[pageerror] ${e.message}`))
  page.on('requestfailed', (r) => lines.push(`[requestfailed] ${r.url()} ${r.failure()?.errorText ?? ''}`))
}

async function waitFor(page, w) {
  if (w === undefined || w === null || w === '') return
  if (/^\d+$/.test(String(w))) await page.waitForTimeout(Number(w))
  else await page.waitForSelector(String(w), { timeout: 30000 })
}

async function capture(page, outDir, name, { full = false } = {}) {
  await mkdir(outDir, { recursive: true })
  const file = join(outDir, `${name}.png`)
  await page.screenshot({ path: file, fullPage: full })
  console.log('captura  ' + file)
  return file
}

async function dumpConsole(outDir, name, lines) {
  await mkdir(outDir, { recursive: true })
  const file = join(outDir, `${name}.console.log`)
  await writeFile(file, lines.join('\n') + '\n')
  console.log(`consola  ${file} (${lines.length} lineas)`)
  return file
}

async function withBrowser(fn) {
  const browser = await chromium.launch()
  try {
    return await fn(browser)
  } finally {
    await browser.close()
  }
}

async function makePage(browser, viewportName) {
  const vp = VIEWPORTS[vpName(viewportName)]
  const context = await browser.newContext({
    viewport: { width: vp.width, height: vp.height },
    isMobile: vp.isMobile,
    deviceScaleFactor: vp.scale,
    ignoreHTTPSErrors: true,
  })
  return context.newPage()
}

async function goto(page, url) {
  await page.goto(url, { waitUntil: 'load', timeout: 45000 })
}

// targetsDe decide que tamanos pide el usuario para 'shot'.
function targetsDe(opts) {
  if (opts.viewport) return [vpName(opts.viewport)]
  if (opts.all) return ['pc', 'tablet', 'phone']
  if (opts.both) return ['pc', 'phone']
  if (opts.tablet) return ['tablet']
  if (opts.mobile) return ['phone']
  return ['pc']
}

async function cmdShot(positionals, opts) {
  const url = positionals[0]
  if (!url) fail('falta la URL: pw-ia shot <url> [opciones]')
  const outDir = resolve(opts.out ?? 'out')
  const base = opts.name ?? 'shot'
  const targets = targetsDe(opts)
  await withBrowser(async (browser) => {
    for (const view of targets) {
      const page = await makePage(browser, view)
      const lines = []
      if (opts.console) attachConsoleSink(page, lines)
      await goto(page, url)
      await waitFor(page, opts.wait)
      const name = targets.length > 1 ? `${base}-${view}` : base
      await capture(page, outDir, name, { full: opts.full })
      if (opts.console) await dumpConsole(outDir, name, lines)
      await page.context().close()
    }
  })
}

async function cmdConsole(positionals, opts) {
  const url = positionals[0]
  if (!url) fail('falta la URL: pw-ia console <url> [opciones]')
  await withBrowser(async (browser) => {
    const page = await makePage(browser, vpName(opts.viewport ?? (opts.tablet ? 'tablet' : opts.mobile ? 'phone' : 'pc')))
    const lines = []
    attachConsoleSink(page, lines)
    await goto(page, url)
    await waitFor(page, opts.wait)
    if (opts.out) {
      await writeFile(resolve(opts.out), lines.join('\n') + '\n')
      console.log(`consola  ${resolve(opts.out)} (${lines.length} lineas)`)
    } else {
      console.log(lines.join('\n'))
    }
  })
}

// cargarPasos devuelve { steps, out, viewport } del archivo de flujo.
async function cargarPasos(file) {
  const spec = JSON.parse(await readFile(resolve(file), 'utf8'))
  const steps = Array.isArray(spec) ? spec : spec.steps
  if (!Array.isArray(steps)) fail('el archivo debe ser un arreglo de pasos o { "steps": [...] }')
  return { steps, out: Array.isArray(spec) ? undefined : spec.out, viewport: Array.isArray(spec) ? undefined : spec.viewport }
}

// runFlow ejecuta los pasos en un tamano y guarda en outDir. Antepone el prefijo a cada
// captura/consola (lo usa qc para no pisar nombres entre tamanos).
async function runFlow(browser, steps, viewport, outDir, prefix = '') {
  await mkdir(outDir, { recursive: true })
  const page = await makePage(browser, viewport)
  const lines = []
  attachConsoleSink(page, lines)
  let i = 0
  for (const step of steps) {
    i += 1
    if (step.goto !== undefined) await goto(page, interp(step.goto))
    else if (step.fill !== undefined) await page.fill(step.fill, interp(step.value ?? ''))
    else if (step.click !== undefined) await page.click(step.click)
    else if (step.press !== undefined) await page.keyboard.press(step.press)
    else if (step.wait !== undefined) await waitFor(page, step.wait)
    else if (step.shot !== undefined) await capture(page, outDir, prefix + step.shot, { full: !!step.full })
    else if (step.console !== undefined) await dumpConsole(outDir, prefix + step.console, lines)
    else fail(`paso ${i} no reconocido: ${JSON.stringify(step)}`)
  }
  await page.context().close()
}

async function cmdFlow(positionals, opts) {
  const file = positionals[0]
  if (!file) fail('falta el archivo de pasos: pw-ia flow <pasos.json>')
  const { steps, out, viewport } = await cargarPasos(file)
  const outDir = resolve(opts.out ?? out ?? 'out')
  const view = vpName(opts.viewport ?? (opts.tablet ? 'tablet' : opts.mobile ? 'phone' : viewport ?? 'pc'))
  await withBrowser((browser) => runFlow(browser, steps, view, outDir, ''))
}

// cmdQc corre el mismo flujo en PC, tablet y telefono: control de calidad responsive.
async function cmdQc(positionals, opts) {
  const file = positionals[0]
  if (!file) fail('falta el archivo de pasos: pw-ia qc <pasos.json>')
  const { steps, out } = await cargarPasos(file)
  const outBase = resolve(opts.out ?? out ?? 'qc')
  const views = opts.viewport ? [vpName(opts.viewport)] : QC_VIEWS
  await withBrowser(async (browser) => {
    for (const view of views) {
      console.log(`== ${view} ==`)
      await runFlow(browser, steps, view, join(outBase, view), '')
    }
  })
  console.log(`\nControl de calidad en ${outBase} (una carpeta por tamano: ${views.join(', ')}).`)
}

const HELP = `pw-ia — Playwright para las IAs (capturas, consola, flujos y control de calidad)

Uso:
  pw-ia shot <url> [--out DIR] [--name BASE] [--pc|--tablet|--mobile|--both|--all] [--viewport NAME] [--full] [--wait SEL|MS] [--console]
  pw-ia console <url> [--out ARCHIVO] [--tablet|--mobile] [--wait SEL|MS]
  pw-ia flow <pasos.json> [--out DIR] [--tablet|--mobile|--viewport NAME]
  pw-ia qc <pasos.json> [--out DIR] [--viewport NAME]     # corre el flujo en PC, tablet y telefono

Tamanos: pc 1440x900 · tablet 820x1180 · phone/movil 390x844.
  --both = pc + phone · --all = pc + tablet + phone · --viewport fija uno (pc|tablet|phone).

Opciones:
  --out      carpeta (shot/flow/qc) o archivo (console). Por defecto: out/ (qc: qc/)
  --name     nombre base del PNG (shot). Por defecto: shot
  --full     pagina completa (scroll)
  --wait     espera un selector CSS, o milisegundos si es un numero
  --console  ademas del PNG, guarda consola y errores en <name>.console.log

Pasos de flow/qc (JSON: arreglo, o { "viewport", "out", "steps":[...] }):
  { "goto": "http://127.0.0.1:8088/" }
  { "fill": "input[autocomplete=username]", "value": "\${PW_USER}" }   // \${VAR} = variable de entorno
  { "click": "button[type=submit]" }
  { "wait": "nav" }            // selector, o un numero = milisegundos
  { "press": "Enter" }
  { "shot": "pantalla", "full": true }
  { "console": "pantalla" }    // vuelca consola/errores a pantalla.console.log

qc guarda cada tamano en su subcarpeta: <out>/pc, <out>/tablet, <out>/phone.
Las credenciales van por variables de entorno (\${PW_USER}...), nunca escritas en el JSON.`

async function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      out: { type: 'string' },
      name: { type: 'string' },
      wait: { type: 'string' },
      viewport: { type: 'string' },
      pc: { type: 'boolean', default: false },
      tablet: { type: 'boolean', default: false },
      mobile: { type: 'boolean', default: false },
      both: { type: 'boolean', default: false },
      all: { type: 'boolean', default: false },
      full: { type: 'boolean', default: false },
      console: { type: 'boolean', default: false },
      help: { type: 'boolean', short: 'h', default: false },
    },
  })
  const [cmd, ...rest] = positionals
  if (values.help || !cmd) {
    console.log(HELP)
    process.exit(cmd ? 0 : 1)
  }
  if (cmd === 'shot') await cmdShot(rest, values)
  else if (cmd === 'console') await cmdConsole(rest, values)
  else if (cmd === 'flow') await cmdFlow(rest, values)
  else if (cmd === 'qc') await cmdQc(rest, values)
  else fail(`comando desconocido: ${cmd} (usa shot | console | flow | qc, o --help)`)
}

main().catch((err) => fail(err?.message ?? String(err)))
