# OMNI | Technology Venture investor pitch

**Milestone 15A • December 30, 2026 • Pre-revenue planning scenario**

## The pitch

Small software teams can check that a feature works and still miss where a new user gets stuck. OMNI lets an engineer assign a task to a simulated persona, watch the browser journey and inspect the evidence behind the feedback. The engineer decides which issues are worth fixing. Human usability testing remains essential.

Our first customers to investigate are small software teams shipping web applications. We plan to recruit 30 engineers through direct outreach. We will ask them to bring an authorized staging task, reproduce one finding and decide whether they would pay to repeat the exercise.

**Proposed classroom ask — up to $300 for a 90-day validation pilot.** The investment buys evidence about usefulness, repeat use and willingness to pay. No funding has been received or equity terms agreed. This is a proposed ceiling based on a budget, not a claim of historical expenditure.

## What has the founder invested?

All amounts are USD. Keep receipts private. Record the paid date, actual currency, settled amount including fees, OMNI allocation and a non-sensitive receipt reference when available.

| Item | Evidence and classification | Amount attributable to OMNI |
| --- | --- | --- |
| ChatGPT Plus | Founder reports month three at $20/month. Three billed months would total $60 before taxes and fees | Pending payment and project-use confirmation |
| myomni.tech | Acquisition receipt pending. $11 was an example alternative price. Registrar displayed $89.99 for a future renewal | Unknown |
| AWS | Free Plan showed $69.14 remaining. December net cost rounded to $0.00 at inspection. Billing can lag | $0 reported net at inspection |
| Oracle and Gemini | Billing statements pending. Separate developer test calls from customers’ BYOK usage | Unknown |
| Founder labour | No verified time log or agreed hourly rate | Record hours separately from cash |

**Actual total invested remains open.** Add settled project payments and the documented project share of shared subscriptions. For example, three confirmed $20 payments at 50% project use would allocate $30. Do not count credits as revenue, add avoided costs to investment or infer OMNI usage from the whole AWS account balance. Earlier AWS workloads shared that account.

## AWS after credits expire

The following is a zero-credit forecast in USD for the deployed Linux instance in Northern Virginia. No paid conversion has been authorized. Continuing on AWS requires an explicit [plan decision](https://aws.amazon.com/free/free-tier-faqs/) before access ends. The current schedules expire February 9 and would need extending separately.

| Service and rate basis | 30 days, 12 h/day | 30 days, 24 h/day |
| --- | ---: | ---: |
| [EC2 On-Demand](https://aws.amazon.com/ec2/pricing/on-demand/) m7i-flex.large at $0.09576/hour, AWS Pricing API lookup during deployment | $34.47 | $68.95 |
| [Encrypted gp3 disk](https://aws.amazon.com/ebs/pricing/) at estimated $0.08/GB-month for 30 GB with baseline performance | $2.40 | $2.40 |
| [Public IPv4](https://aws.amazon.com/vpc/pricing/) retained all 720 hours at $0.005/hour | $3.60 | $3.60 |
| [EventBridge Scheduler](https://aws.amazon.com/eventbridge/pricing/) with 60 calls at pilot hours or none for continuous use, assuming available free allowance | $0 | $0 |
| Internet egress assuming total eligible account usage stays within 100 GB/month | $0 | $0 |
| **AWS baseline before tax** | **$40.47** | **$74.95** |
| **365-day AWS forecast using unrounded rates and 12 storage months** | **$492.03** | **$911.46** |

Stopping EC2 saves compute charges. Disk and address costs continue. Continuous service adds about $34.47 per 30 days, roughly three additional $11.50 contributions. Without other overhead the example needs four paying users at pilot hours or seven for continuous service.

PostgreSQL, Caddy, Docker and Playwright share the instance. There is no separate RDS, managed load balancer or Kubernetes cluster in this baseline. Price those before provisioning. Measure outbound traffic, off-host backups, logs, email and extra disk usage separately. Unpriced costs remain open. Customer BYOK usage is external to AWS and developer API tests belong in the founder ledger.

For a full-year planning scenario, allocating all 12 months of ChatGPT Plus at $20 and one domain renewal at the displayed $89.99 adds $329.99. This brings the combined annual subtotal to **$822.02** at pilot hours or **$1,241.45** continuously. Confirm renewal pricing and subscription allocation first. Neither subtotal includes salaries, tax or variable customer costs.

## Why ask for $300?

| Proposed use | Basis | Ceiling |
| --- | --- | ---: |
| Hosting continuity | 90 days × 12 hours × $0.09576 compute, plus 2,160 public IP hours × $0.005 and 3 months × 30 GB × $0.08 storage. Rounded up from $121.42 | $122 |
| Participant time | Proposed $5 thank-you for each of 30 completed research sessions, regardless of feedback | $150 |
| Backup and recovery | Spending cap pending storage quote and restore test | $28 |
| **Maximum** | **No founder salary, paid acquisition or managed cluster included** | **$300** |

Draw only the uncovered amount. Subtract confirmed pilot credits, unused incentives and any unneeded reserve. If credits actually cover $55.31 of the same 90 days, the maximum draw falls to $244.69. Confirm dates and invoices before using that figure. The current AWS window ends February 10, 2027 at the latest. The 90-day plan requires a separate hosting decision before expiry. This proposal does not authorize paid spending.

## How the business could make money

Test one $15/month developer plan with 50 evaluations. Engineers bring their own model key. Ask for an actual paid commitment after the pilot. A survey answer alone is not revenue.

The following sensitivity test assumes $0.05 of additional cost per evaluation and $1 per subscriber for fees and support. Both are placeholders. Base server cost is $40.47 per 30 days at 12 hours daily. Do not count the base server twice. Replace each assumption with measured costs before claiming profitability.

| Paying customers | Monthly revenue | Variable costs at full use | Balance after base hosting |
| ---: | ---: | ---: | ---: |
| 0 | $0 | $0 | −$40.47 |
| 3 | $45 | $10.50 | −$5.97 |
| 4 | $60 | $14 | $5.53 |
| 10 | $150 | $35 | $74.53 |

Each subscriber contributes $11.50 in this example. Four cover the modelled hosting and variable costs. Full business break-even must also include labour, marketing, renewals, taxes and all other overhead. The 30 testers are prospective participants, with no assumed conversion rate.

## How we decide whether to scale

- Days 1–30. Instrument usage and establish the baseline. Record billed service costs before credits, credits applied, net cash, CPU, memory, browser minutes, queue delays, retries and evidence bytes. Separate fixed costs from incremental usage.
- Days 31–60. Run supervised sessions. Count invitations, participants, unique reproducible findings, repeat users and time saved against a comparable manual task. Include unsuccessful runs in the cost numerator.
- Days 61–90. Test the $15 offer. Compare paying customers with revised break-even. Proposed decision gate is four paying customers and positive measured contribution per subscriber. Record actual cancellations and reasons for declining.
- Before adding a worker, measure queue delays under realistic load. Compare additional monthly cost with additional paying demand. At $11.50 contribution, an extra $40.47 of capacity needs four additional subscribers to cover it. Benchmark again before assuming linear scaling.

## Milestone log

| Milestone | Investment and evidence | Next decision |
| --- | --- | --- |
| 15A | [Private AWS deployment](AWS_DEPLOYMENT.md). Estimated $55.31 in credits for 41 days. No verified customer sales reported | Reconcile founder receipts, isolate pilot usage and validate pricing |

At every milestone append the date, cash paid, credits applied, founder hours, pilot evidence and revised funding gap. Mark unknown amounts pending. Reconcile with [FYP](FYP.md) and [DevOps](DEVOPS.md) before committing.

## P1 • 31 December 2026 • Small cohort first

Measure the funnel from verification request to verified engineer, first dashboard visit, first useful finding and repeat use. Count consenting participants separately from test accounts. [Resend Free](https://resend.com/pricing) is the selected sender plan. Limit delivery to the free allowance, monitor bounces and count resends. The application guard resets when the process restarts. No paid email spend authorized. Founder time, actual email costs and customer conversions pending. No change to the funding ask.

### 2026-12-31 — Sender domain verified

Resend confirmed myomni.tech for outbound email in Tokyo. DKIM and both sending aliases passed. DMARC is monitoring only. The pilot uses Resend Free. AWS web and database containers passed health checks. The web container authenticated to Resend over TLS (SMTP 235) with its mounted secret. Resend reported one backend verification email delivered to Gmail. The owner confirmed receipt. Public email-verified engineer registration and dashboard reads opened on HTTPS. Checks from EC2 loopback outside the operator allowlist reached signup validation and rejected admin and run requests. No hosted signup has yet been completed. The local Chrome test used simulated delivery. Public users cannot start evaluations or save dashboard changes.

On 2026-12-31 both existing accounts (one admin and one engineer) were copied to the empty AWS accounts table and verified after commit. No local records were removed. Historical projects and reports were outside this transfer. Exclude both accounts from new signup metrics. Live sign-in remains to be tested.

The subsequent engineer workspace migration verified 454/454 file checksums and 175 PostgreSQL documents. The AWS dashboard index returned 42 browser, 4 mobile and 2 screenshot reports, 2 projects and 9 personas. These imported records are historical data, not new pilot usage. Local copies were retained.

### Hosted browser pilot

| Date | Milestone | Evidence |
|---|---|---|
| 2026-12-31 | P2 | Enabled a limited public website pilot on existing AWS capacity. No new paid resources provisioned. Incremental credit consumption, developer hours, real Gemini usage, revenue and conversion remain unmeasured. Cap each workspace at 10 evaluation starts per UTC day. Exclude simulated smoke tests and imported reports from customer KPIs. |


### 2026-12-31 — Review plan checks

The review plan separates the customer’s task from the checks used to evaluate it. This change adds no model calls or services. Its effect on review time has not been measured.

The update uses the existing AWS pilot infrastructure.

### 2026-12-31 — Hosted browser preview and outcomes

Step previews use the existing pilot server without another streaming service. Additional bandwidth and browser time depend on page assets and viewer activity. Cost impact has not been measured.

### 2026-12-31 — Pilot survey

The pilot now asks about willingness to pay and optional monthly PKR amounts. Analytics use the latest answer per account. Median price excludes blanks, counts explicit zero and includes conditional responses. Stated preferences do not establish revenue. Keep exported names, emails and free text private and present aggregate results.

### 2026-12-31 — Browser evidence

A 20-step run now targets 20 evidence files instead of 40. Actual disk and bandwidth savings depend on image sizes, retries and preview activity. No measured cost reduction is claimed.

### Milestone 17A — Local MCP over HTTP

The MCP feasibility test reused the existing laptop, Chrome and a simulated provider. No new cloud resources or paid model calls were used. Customer demand, hosted operating costs and compatibility with commercial assistant clients remain unmeasured.

### Milestone 17B — Dashboard authorization for MCP

The local prototype supports assistant-initiated evaluation requests with engineer consent before model use. The test used local infrastructure and simulated replies. No new cloud resources or paid API calls were used. Adoption, hosted client compatibility and customer savings are unmeasured.

| Date | AWS pilot update |
|---|---|
| 2027-01-01 | The pilot survey and optional monthly willingness-to-pay question in PKR are deployed. No new compute instance or plan upgrade. No new spending measurements, survey responses or revenue claims from this deployment. |
| 2027-01-01 | The pilot survey was blocked by the proxy before this fix. Treat missing responses during that period as inconclusive. Synthetic validation data was rolled back and contributes no pilot metrics. |
| 2027-01-01 | [Reasoning strategy](REASONING_STRATEGY.md) — Proposed MCP acquisition and dashboard retention model. Test willingness to pay for browser capacity, storage, collaboration and analytics. Separate customer inference expense from OMNI costs. No new spend, sales or validated savings reported. |
| 2027-01-01 | 17C.1 added optional per-reply usage metadata locally. No paid inference, new cloud resources or live provider calls during validation. Missing token counts stay unknown. Cross-provider pricing, usage totals and savings remain unmeasured. |
| 2027-01-01 | 17C.2 — BYOK provider choice expanded locally. No inference spend or verified savings. |
| 2027-01-01 | 17C.3 — Local assistant turns avoid OMNI model calls. Client allowances and conversion remain unknown. |
| 2027-01-01 | 17C.4 — 16.2% fewer prompt tokens in offline replay. No observed dollar savings or paid inference. |
| 2027-01-01 | 17C.5 — No live platform coverage or paid usage assumed. |
| 2027-01-01 | 17D.1 — Dashboard links available for local evaluation. Engagement unmeasured. |
| 2027-01-01 | 17D.2 — History and comparison available locally. No measured adoption or conversion yet. |
| 2027-01-02 | Existing AWS pilot updated without provisioning new resources. No inference or adoption measurement in this rollout. |
| 2027-01-02 | Two-field dashboard setup and connected reasoning defaults. Impact on onboarding remains unmeasured. |
| 2027-01-02 | 17E — Operator confirms Free tier with billing disabled. No paid fallback. Shared quota may interrupt runs. Adoption and real cost remain unmeasured. |
| 2027-01-02 | 17E deployed on existing resources. No new infrastructure or billing upgrades. |
