import { execFileSync, spawnSync } from 'node:child_process'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import process from 'node:process'

const mode = process.argv[2] ?? 'demo'
if (!new Set(['gold', 'functional', 'load', 'demo']).has(mode)) throw new Error(`unknown live suite: ${mode}`)

const frontendDir = resolve('.')
const repoRoot = resolve(frontendDir, '..')
const runId = process.env.PENTEST_RUN_ID ?? new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z')
const outputDir = resolve(process.env.PENTEST_OUTPUT_DIR ?? resolve(repoRoot, 'data/laws/eval/live_playwright_gold', runId))
const targetUrl = process.env.PENTEST_BASE_URL ?? 'https://hoidapgiaothong.pqt69.site/chat'
const apiOrigin = process.env.PENTEST_API_ORIGIN ?? 'https://apihoidapgiaothong.pqt69.site'
const python = process.env.PENTEST_PYTHON ?? (process.platform === 'win32' ? 'py' : 'python3')
const env = { ...process.env, LIVE_PENTEST: '1', PENTEST_RUN_ID: runId, PENTEST_OUTPUT_DIR: outputDir, PENTEST_BASE_URL: targetUrl, PENTEST_API_ORIGIN: apiOrigin }
await mkdir(outputDir, { recursive: true })

const commandResults = []
function run(command, args, label) {
  const result = spawnSync(command, args, { cwd: frontendDir, env, stdio: 'inherit', shell: false })
  const code = result.status ?? 1
  commandResults.push({ label, code })
  return code
}
function git(args, fallback = 'unknown') {
  try { return execFileSync('git', args, { cwd: repoRoot, encoding: 'utf8' }).trim() || fallback } catch { return fallback }
}
async function readJson(name) {
  try { return JSON.parse(await readFile(resolve(outputDir, name), 'utf8')) } catch { return null }
}

let healthStatus = null
let healthBody = null
let frontendStatus = null
try {
  const [health, frontend] = await Promise.all([
    fetch(`${apiOrigin}/health/ready`, { signal: AbortSignal.timeout(15_000) }),
    fetch(targetUrl, { signal: AbortSignal.timeout(15_000) }),
  ])
  healthStatus = health.status
  frontendStatus = frontend.status
  healthBody = await health.json().catch(() => null)
} catch (error) {
  healthBody = { error: error instanceof Error ? error.message : String(error) }
}
const preflight = { checkedAt: new Date().toISOString(), targetUrl, apiOrigin, frontendStatus, healthStatus, ready: frontendStatus === 200 && healthStatus === 200 && healthBody?.ok === true }
await writeFile(resolve(outputDir, 'preflight.json'), `${JSON.stringify({ ...preflight, health: healthBody }, null, 2)}\n`, 'utf8')

const manifest = {
  runId, startedAt: new Date().toISOString(), mode, branch: git(['branch', '--show-current']), commit: git(['rev-parse', 'HEAD']),
  dirty: Boolean(git(['status', '--porcelain'], '')), targetUrl, apiOrigin,
  playwrightVersion: JSON.parse(await readFile(resolve(frontendDir, 'node_modules/playwright/package.json'), 'utf8')).version,
  thresholds: { factRecall: 0.85, citationRecall: 0.80, citationPrecision: 0.90, successRate: 0.93, terminalP95Ms: 30000 },
}
await writeFile(resolve(outputDir, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`, 'utf8')

let decision = 'PASS'
if (!preflight.ready) {
  decision = 'BLOCKED_INFRA'
} else {
  if (mode === 'demo' && run(process.execPath, ['scripts/live-pentest.mjs'], 'security') !== 0) decision = 'FAIL'
  if (mode === 'gold' || mode === 'demo') {
    const fixture = resolve(frontendDir, 'e2e/fixtures/live-gold-cases.json')
    if (run(python, ['../tools/eval/export_live_gold_playwright_cases.py', '--output', fixture], 'gold-export') !== 0) decision = 'FAIL'
    else {
      const goldFixture = JSON.parse(await readFile(fixture, 'utf8'))
      manifest.goldSourceSha256 = goldFixture.source_sha256
      manifest.selectedGoldCaseIds = goldFixture.cases.map(item => item.id)
      await writeFile(resolve(outputDir, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`, 'utf8')
    }
    if (run(process.execPath, ['node_modules/@playwright/test/cli.js', 'test', 'e2e/live-gold-rag.spec.ts', '--reporter=line'], 'gold-browser') !== 0) decision = 'FAIL'
    if (run(python, ['../tools/eval/score_live_playwright_gold.py', '--results', resolve(outputDir, 'gold-results.jsonl'), '--output-dir', outputDir], 'gold-score') !== 0) decision = 'FAIL'
  }
  if ((mode === 'functional' || mode === 'demo') && run(process.execPath, ['node_modules/@playwright/test/cli.js', 'test', 'e2e/live-functional-pentest.spec.ts', '--reporter=line'], 'functional') !== 0) decision = 'FAIL'
  if ((mode === 'load' || mode === 'demo') && run(process.execPath, ['node_modules/@playwright/test/cli.js', 'test', 'e2e/live-light-load.spec.ts', '--reporter=line'], 'load') !== 0) decision = 'FAIL'
}

const gold = await readJson('gold-summary.json')
if (decision === 'PASS' && gold?.decision === 'PASS_WITH_REVIEW') decision = 'PASS_WITH_REVIEW'
if (gold?.decision === 'FAIL') decision = 'FAIL'
const functional = await readJson('functional-results.json')
const security = await readJson('security-results.json')
const load = await readJson('load-results.json')
const report = `# Live demo pentest report\n\nDecision: **${decision}**\n\n` +
  `- Run: ${runId}\n- Target: ${targetUrl} -> ${apiOrigin}\n- Branch/commit: ${manifest.branch} / ${manifest.commit}\n` +
  `- Preflight: FE ${frontendStatus ?? 'unavailable'}, API ${healthStatus ?? 'unavailable'}\n` +
  `- Gold: ${gold ? `${gold.terminalCount}/${gold.caseCount} terminal; fact ${gold.requiredFactRecall.toFixed(3)}; citation ${gold.citationRecall.toFixed(3)}/${gold.citationPrecision.toFixed(3)}; refusal ${gold.refusalCorrect}/${gold.refusalTotal}; p95 ${gold.latencyP95Ms} ms` : 'not run'}\n` +
  `- Functional: ${functional ? `${functional.failures?.length ?? 0} failures` : 'not run'}\n` +
  `- Security: ${security ? `${security.verificationFailures?.length ?? 0} failures` : 'not run'}\n` +
  `- Load: ${load ? `${load.failures?.length ?? 0} failures; health ${load.postBurstHealthStatus}` : 'not run'}\n` +
  `- Known gaps: ${functional?.knownGaps?.length ? functional.knownGaps.join('; ') : 'none reported by the functional suite'}\n\n` +
  `Commands: ${commandResults.map(item => `${item.label}=${item.code}`).join(', ') || 'not run (infrastructure blocked)'}\n`
await writeFile(resolve(outputDir, 'report.md'), report, 'utf8')
await writeFile(resolve(outputDir, 'decision.json'), `${JSON.stringify({ decision, commandResults }, null, 2)}\n`, 'utf8')
console.log(`\nDecision: ${decision}\nArtifacts: ${outputDir}`)
if (decision === 'FAIL' || decision === 'BLOCKED_INFRA') process.exitCode = 1
