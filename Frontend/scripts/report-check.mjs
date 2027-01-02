import assert from 'node:assert/strict';
globalThis.localStorage = { getItem: () => null };
const { state } = await import('../src/state.js');
const { report, reportRows } = await import('../src/pages/reports.js');
state.report = { kind: 'exploration', persona: 'Visitor', findings: [],
  journey_summary: {text: 'Recorded task <example>', outcome: 'Completion not verified'},
  review_status: 'not_completed' };
let html = report();
assert.ok(html.includes('Recorded task &lt;example&gt;'));
assert.ok(html.includes('Task completion confirmed? No'));
assert.ok(!html.includes('Flow coverage'));
state.report.outcome_verification = {reason: 'Endpoint inspected', evidence: [
  {id: 'sample-1', at: '2026-11-07', step: 1, conditions: {product_name: '<Lamp>'}, observed: {quantity: '2'}}
], limitations: ['Observable endpoint only']};
state.report.execution_status = 'finished';
state.report.journey_summary = {text: 'Cart inspected', outcome: 'Configured endpoint not satisfied'};
html = report();
assert.ok(html.includes('Task completion confirmed? No'));
assert.ok(html.includes('verification-sample-1'));
assert.ok(html.includes('&lt;Lamp&gt;'));
assert.ok(html.includes('Observable endpoint only'));
state.reportTab = 'Evidence';
state.evidence = [1, 2].map(step => ({step, action: 'click', result: 'executed', elapsed_seconds: 65,
  before: {}, after: {url: 'https://example.test/'}, screenshots: {after: `/step-${step}.png`},
  capture_metadata: {after: {sha256: 'identical', ready: false, pending_images: 1}}}));
html = report();
assert.equal((html.match(/<img /g) || []).length, 2);
assert.ok(html.includes('View earlier capture'));
assert.ok(html.includes('01:05'));
assert.ok(html.includes('Time not recorded'));
assert.ok(html.includes('No saved image'));
state.evidence = state.evidence.map(row=>({...row,capture_policy:'after_only'}));
html = report();
assert.equal((html.match(/<img /g) || []).length, 2);
assert.ok(!html.includes('No saved image') && !html.includes('Before action'));
assert.ok(html.includes('evidence limitation'));
state.report = {kind: 'screenshot', persona: 'Visitor', findings: []};
state.reportTab = 'Overview';
html = report();
assert.ok(html.includes('Review cases'));
assert.ok(!html.includes('Persona journey evidence'));
console.log('Report rendering checks passed: legacy reports, evidence gaps, duplicate captures and screenshot reviews.');

state.report = {kind: 'exploration', persona: 'Visitor', findings: [], evidence_incomplete: true};
state.reportTab = 'Evidence';
state.evidence = [{step: 1, action: 'click', action_status: 'outcome_unknown', dispatch_state: 'started',
  evidence_gaps: ['After-observation unavailable; resulting page state is unknown.'], before: {}, after: {}}];
html = report();
assert.ok(html.includes('outcome_unknown'));
assert.ok(html.includes('Incomplete evidence'));
assert.ok(html.includes('resulting page state is unknown'));
assert.ok(reportRows([state.report]).includes('Incomplete evidence'));
console.log('Action journal rendering checks passed: uncertain dispatch, missing observations and library warning.');

state.reportTab = 'Overview';
state.report = {kind: 'exploration', persona: 'Visitor', review_status: 'completed', finding_validation_version: '1.0',
  journey_summary: {outcome: 'Completion not verified', text: 'Recorded journey only'},
  verified_observations: [{id: 'step-1-text-0', statement: 'Recorded page text: <error>', classification: 'observed_browser_event', affected_page: 'https://shop.test/form', limitations: ['Sample only']}],
  findings: [{version: '1.0', classification: 'ux_hypothesis', validation_status: 'requires_developer_review',
    category: 'error_recovery', issue: 'Review recovery guidance', affected_page: 'https://shop.test/form',
    observed_symptom: ['Recorded error text'], hypothesis: 'An example could help.', potential_user_impact: 'May help recovery.',
    expected_behavior: 'Show an example.', suggested_improvement: 'Add an email example.',
    reproduction_steps: [{step: 1, action: 'click', control: 'Continue', url: 'https://shop.test/form', result: 'executed'}],
    observation_ids: ['step-1-text-0'], supporting_evidence: [{source: 'screenshot', step: 1, phase: 'after', availability: 'missing'}],
    limitations: ['Semantic relevance is not proven']}],
  unsupported_claims: [{reason: 'Task outcomes cannot come from the model.', proposal: {issue: 'The task succeeded <script>'}}]};
html = report();
assert.ok(!html.includes('Verified observations'));
assert.ok(!html.includes('step-1-text-0'));
assert.ok(!html.includes('Recorded page text:'));
assert.ok(html.indexOf('Task outcome and recorded journey') < html.indexOf('Potential UX issues'));
assert.ok(html.includes('UX hypothesis · Developer review required'));
assert.ok(html.includes('Reproduction steps from the recorded run'));
assert.ok(html.includes('Before/after evidence'));
assert.ok(html.includes('after screenshot: missing'));
assert.ok(html.includes('Suggested improvement — proposed'));
assert.ok(html.includes('Semantic accuracy has not been proven'));
assert.ok(html.includes('Unsupported or unverified assertions'));
assert.ok(html.includes('&lt;script&gt;'));
assert.ok(!html.includes('<script>'));
state.report.findings = [{issue: 'Legacy unsupported diagnosis', explanation: 'Model-declared conclusion'}];
html = report();
assert.ok(html.includes('Historical assertion: claim-level validation was not run.'));
assert.ok(!html.includes('UX hypothesis · Developer review required'));
console.log('Claim rendering checks passed: fact/hypothesis separation, reproduction, uncertainty, legacy assertions and escaping.');

assert.ok(html.includes('Perception policy: not recorded'));
for (const mode of ['neutral_passthrough', 'provisional_pilot_v1']) {
  state.report.perception_policy = {mode, parameter_status: 'provisional', human_calibrated: false,
    parameters: {candidate_budget: mode === 'neutral_passthrough' ? null : 16}, policy_rejections: 1,
    mixed_policy_history: true, recorded_decisions: [{step: 1, mode, observed_controls: 40,
      projected_controls: 16, actionable_controls: 16, rejected: true}], limitations: ['Engineering hypothesis only.']};
  html = report();
  assert.ok(html.includes(mode));
  assert.ok(html.includes('No human-data calibration is active'));
  assert.ok(html.includes('decision rejected'));
  assert.ok(html.includes('do not treat it as a matched single-mode benchmark'));
  assert.ok(html.includes('Engineering hypothesis only.'));
}
state.report.perception_policy.parameters.candidate_budget = '<script>unsafe</script>';
state.report.perception_policy.policy_rejections = '<img src=x onerror=alert(1)>';
html = report();
assert.ok(!html.includes('<script>'));
assert.ok(!html.includes('<img src=x'));
assert.ok(html.includes('&lt;script&gt;unsafe'));
console.log('Perception policy rendering checks passed: modes, provisional status, counts, mixed histories and escaping.');

state.report.perception_policy.recorded_decisions[0] = {step: 1, mode: 'provisional_pilot_v1', scan_pass: 2,
  scan_available: false, text: {exposed_fragments: 10, observed_fragments: 30, source_status: 'partial', partial: true}};
html = report();
assert.ok(html.includes('scan pass 2'));
assert.ok(html.includes('scanning unavailable or exhausted'));
assert.ok(html.includes('text 10 exposed / 30 observed'));
assert.ok(html.includes('text coverage limited'));
console.log('Geometry text and scan reporting checks passed.');

state.report.review_status = 'unavailable';
state.report.review_disposition = 'all_rejected';
state.report.review_error = 'The provider responded. Evidence validation rejected every proposed claim.';
state.reportTab = 'Overview';
html = report();
assert.ok(html.includes('No usable persona comments'));
assert.ok(!html.includes('Evidence validation rejected every proposed claim'));
console.log('Evidence-validation review disposition rendering passed.');

state.report.objective_report = {
  verdict: "Task Not Completed", explanation: "Confirmation missing.",
  objectives: [{expected: "Search <catalog>", status: "Unable to verify", actual: "Search was filled.",
    reason_certainty: "Unknown", steps: [2]}]
};
html = report();
for (const text of ["Task completion confirmed? No", "Search &lt;catalog&gt;", "Unable to verify", "Journey evidence, steps 2"])
  assert.ok(html.includes(text));
console.log("Objective verdict, uncertainty, evidence and escaping checks passed.");

state.report.interaction_budget = {initial_budget:3, extension_count:1, absolute_ceiling:8,
  total_interactions:5, executed_interactions:4, completed:["Open site"], remaining:["Find tea"],
  outcome:"Stopped — Resource Limit Reached", execution_status:"partial",
  extensions:[{step:3, reason:"Observed new results"}]};
html = report();
for (const text of ["Task completion confirmed? No","Initial estimate 3","Journal entries 5",
                    "Browser actions executed 4","Step 3 · Observed new results"])
  assert.ok(html.includes(text));
console.log("Adaptive interaction budget rendering passed.");

state.report.objective_report.executive_status = "COMPLETION UNVERIFIED";
state.report.objective_report.objectives[0].verification_status = "UNVERIFIED";
state.report.objective_report.objectives[0].evidence = [{
  step:2, action:"click", execution:"executed", dispatch:"acknowledged", after_available:false
}];
html = report();
assert.ok(html.includes("Task completion confirmed? No"));
assert.ok(html.includes("click · executed · acknowledged"));
assert.ok(html.includes("After-observation unavailable"));
console.log("Independent verdict and execution evidence rendering passed.");

state.report.interaction_budget.mode = "fixed_pilot";
state.report.interaction_budget.absolute_ceiling = 25;
state.report.interaction_budget.dispatched_interactions = 25;
state.report.interaction_budget.extension_count = 0;
state.report.interaction_budget.extensions = [];
html = report();
assert.ok(html.includes("Fixed pilot limit 25"));
assert.ok(html.includes("Dispatched 25"));
assert.ok(html.includes("Task completion confirmed? No"));
console.log("Fixed pilot limit and independent verdict rendering passed.");
state.report.case_results = [{title: "<script>check</script>", expected: "Cart", status: "Blocked", reason: "Consent", steps: [3]}];
html = report();
assert.ok(html.includes("Selected checks") && html.includes("Steps: 3"));
assert.ok(html.includes("&lt;script&gt;check") && !html.includes("<script>check"));
console.log("Selected case evidence and escaping passed.");

const { plan } = await import('../src/pages/testing.js');
state.plan = {method:'live', persona:{name:'Visitor'}, cases:[], instructions:'Find a lamp',
  url:'https://example.test', task_readiness:{status:'exploratory', persona:'supported',
    verification:'manual', calibration:'provisional', reasons:[], interpretation:{goals:[
      {intent:'search', text:'Find <lamp>', constraints:{price:[{text:'under $30'}]}},
      {intent:'add_to_cart', text:'Add two', constraints:{items:[{quantity:2, product:'<lamp>'}]}}
    ]}}};
html = plan();
assert.ok(html.includes('under $30') && html.includes('2 &lt;lamp&gt;'));
assert.ok(!html.includes('<lamp>') && !html.includes('[object Object]'));
delete state.plan.task_readiness.interpretation;
assert.ok(plan().includes('Task readiness'));
assert.ok(plan().includes('Test cases') && plan().includes('Persona task'));
console.log('Interpreter constraints, escaping and legacy plans passed.');

const { execution } = await import('../src/pages/testing.js');
state.run = { id:'demo', status:'running', stage:'exploring', provider:'gemini', model:'test-model',
  plan:{ method:'live', cases:[], persona:{ name:'Tester' } }, logs:[], preview:'YWJj' };
html = execution();
assert.ok(html.includes('AI Model · test-model') && html.includes('#execution/demo/watch'));
assert.ok(html.includes('data:image/jpeg;base64,YWJj'));
Object.assign(state.run, {status:'completed', task_outcome:'COMPLETION UNVERIFIED', task_reason:'No cart change'});
html = execution();
assert.ok(!html.includes('data:image/jpeg') && html.includes('No cart change'));
console.log('Execution preview, model label and outcome passed.');

const { analytics, surveyCSV } = await import('../src/pages/survey.js');
const sample = {username:"pilot@test.invalid",display_name:"<admin>",submitted_at:"2026-12-01T10:00:00Z",
  answers:{overall:5,ease:4,usefulness:5,realism:4,monthly_pkr:1200,pay:"Yes",reuse:"Yes",recommend:10,comments:"=1+1"}};
const history = [sample,{...sample,answers:{...sample.answers,overall:1,recommend:0}}];
const stats = analytics(history,2,{rating:"5",from:"2026-11-01",to:"2026-12-24"});
assert.equal(stats.visible.length,1);
assert.ok(stats.html.includes("50%") && stats.html.includes("5.0/5") && stats.html.includes(">100<"));
assert.ok(stats.html.includes("&lt;admin&gt;") && surveyCSV(stats.visible).includes("'=1+1"));
assert.equal(analytics(history,2,{from:"2027-01-01"}).visible.length,0);
console.log("Survey deduplication, filters, NPS, escaping and CSV passed.");

{
  const { historyView } = await import('../src/pages/history.js');
  const baseline = { kind:'exploration', id:'a', target_id:'x', project_id:'p', task:'Find <item>',
    persona:'Visitor', created_at:'2026-12-01', executed:5, comment_count:2, verdict:'TASK COMPLETED' };
  state.projects = [{id:'p',name:'<test>'}];
  state.reports = [baseline, {...baseline,id:'b',persona:'Other',created_at:'2027-01-01',
    executed:3, verdict:'TASK NOT COMPLETED'}, {...baseline,id:'c',target_id:'y', verdict:null},
    {...baseline,id:'d',project_id:'q',persona:'Foreign'}, {...baseline,id:'e',task:'Different'}];
  const html = historyView(null,'a','b');
  assert.match(html,/Persona comparison/);
  assert.match(html,/later run · -2/);
  assert.match(html,/1 unconfirmed/);
  assert.match(html,/2027-01/);
  assert.doesNotMatch(html,/Foreign|<item>|<test>|evidence\/[cde]/);
  assert.match(historyView('q'),/Repeat this task/);
  assert.match(historyView(null,'missing'),/unavailable/);
  state.reports[1].persona = 'Visitor';
  assert.match(historyView(null,'b','a'),/Before and after/);
  console.log('Project history, matched comparisons, escaping and unknown outcomes passed.');
}

{
  const { providerForModel } = await import('../src/pages/settings.js');
  for (const [id, route] of Object.entries({
    'gemini-2.5-flash':'gemini', 'gpt-4o':'openai', 'claude-test':'anthropic',
    'deepseek-chat':'deepseek', 'mistral-large-latest':'mistral',
  })) assert.equal(providerForModel(id), route);
  for (const id of ['gpt-', 'other-model', 'https://example.org', 'gemini-INVALID', 'constructor-test', 'claude-x/y'])
    assert.equal(providerForModel(id), undefined);
  console.log('Model routing and rejected model IDs passed.');
}
