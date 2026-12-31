import {esc, btn} from "../components/ui.js";

const ratings = {overall:"Overall experience", ease:"Ease of use", realism:"Persona realism", usefulness:"Report usefulness"};
const choices = {
  overlooked:["Did OMNI find issues you might have missed?", ["Yes","Partially","No"]],
  reuse:["Would you use OMNI again?", ["Yes","Maybe","No"]],
  pay:["Would you pay for OMNI?", ["Yes","Depends on pricing","No"]]
};
const notes = {improvements:"What could we improve?", features:"What features would you like?", comments:"Comments"};
const labels = {...ratings, recommend:"Likelihood of recommending OMNI (0–10)",
  ...Object.fromEntries(Object.entries(choices).map(([k,[q]])=>[k,q])), monthly_pkr:"Monthly amount (PKR)", ...notes};

export function invitation() {
  return `<section class="panel spacer"><h2>How’s OMNI working for you?</h2>
    <p>Share your experience with the pilot team. Your answers are linked to your account.</p>
    <div class="row">${btn("Give feedback","navigate","primary","feedback")}${btn("Maybe later","dismiss-survey","ghost")}</div></section>`;
}

export function survey(data) {
  const a = data.latest?.answers || {};
  const options = (key, items) => items.map(v=>`<option ${a[key]===v?"selected":""}>${v}</option>`).join("");
  const scale = (key,title) => `<fieldset style="border:0;padding:0;margin:18px 0;min-width:0"><legend>${title}</legend>
    <div style="display:flex;gap:6px">${[1,2,3,4,5].map(n=>`<label class="ghost" style="flex:1;text-align:center;cursor:pointer;padding:10px 2px"><input style="width:auto;margin:0 4px 0 0" type="radio" name="${key}" value="${n}" ${a[key]===n?"checked":""} required>${n}</label>`).join("")}</div></fieldset>`;
  return `<div style="max-width:760px;margin:auto">
    <div class="eyebrow">OMNI pilot</div><h1>Share your experience</h1>
    <p>Tell us about OMNI across your evaluations. Admins can see your name, email and responses. Updates keep previous submissions. Please leave out API keys and private data.</p>
    ${data.latest?`<p role="status" class="hint">Thank you. Feedback saved on ${esc(new Date(data.latest.submitted_at).toLocaleString())}. You can update it below.</p>`:""}
    <form data-form="survey"><section class="panel spacer"><h2>How would you rate OMNI?</h2><small>1 = Poor · 5 = Excellent</small>
    ${Object.entries(ratings).map(([k,t])=>scale(k,t)).join("")}
    </section><section class="panel spacer"><h2>Using OMNI</h2>
    <label>How likely are you to recommend OMNI?<select name="recommend" required><option value="">0 = Not at all likely · 10 = Extremely likely</option>${options("recommend",Array.from({length:11},(_,i)=>i))}</select></label>
    ${Object.entries(choices).map(([k,[title,items]])=>`<label>${title}<select required name="${k}"><option value="">Choose an answer</option>${options(k,items)}</select></label>`).join("")}
    <div id="monthly-price" ${!a.pay||a.pay==="No"?"hidden":""}><label>How much would you pay per month? (PKR, optional)
    <input type="number" name="monthly_pkr" min="0" max="2147483647" step="1" placeholder="Whole rupees" value="${a.monthly_pkr??""}"></label></div></section>
    <section class="panel spacer"><h2>In your own words</h2>
    ${Object.entries(notes).map(([k,t])=>`<label>${t} (optional)<textarea name="${k}" maxlength="2000" rows="3">${esc(a[k])}</textarea></label>`).join("")}
    <button class="primary spacer">${data.latest?"Update feedback":"Submit feedback"}</button></section></form></div>`;
}

export function analytics(rows, total, filters={}) {
  const users = new Set();
  const latest = rows.filter(r=>!users.has(r.username) && users.add(r.username));
  const answers = latest.map(r=>r.answers);
  const n = answers.length;
  const pct = (count,size=n)=>size?Math.round(100*count/size)+"%":"—";
  const count = fn=>answers.filter(fn).length;
  const prices = answers.map(a=>a.monthly_pkr).filter(Number.isInteger).sort((a,b)=>a-b);
  const mid = Math.floor(prices.length/2);
  const median = prices.length?(prices[mid]+prices[Math.ceil(prices.length/2)-1])/2:null;
  const metrics = [["Respondents",n],["Response rate",pct(n,total)],
    ...Object.entries(ratings).map(([k,t])=>[t,n?(answers.reduce((s,a)=>s+a[k],0)/n).toFixed(1)+"/5":"—"]),
    ["Would use again",pct(count(a=>a.reuse==="Yes"))],["Would pay (yes)",pct(count(a=>a.pay==="Yes"))],
    ["Depends on pricing",pct(count(a=>a.pay==="Depends on pricing"))],
    ["NPS",n?Math.round(100*(count(a=>a.recommend>=9)-count(a=>a.recommend<=6))/n):"—"],
    ["Median PKR / month ("+prices.length+" answers)",median?.toLocaleString()??"—"]];
  const visible = rows.filter(r=>{
    const day=new Date(r.submitted_at).toLocaleDateString("sv-SE");
    return (!filters.rating||Number(filters.rating)===r.answers.overall)&&(!filters.from||day>=filters.from)&&(!filters.to||day<=filters.to);
  });
  return {visible,html:`<h2>Feedback &amp; analytics</h2><p>Latest response per engineer · All time · ${total} registered engineers</p>
    <div class="grid cols4">${metrics.map(([k,v])=>`<div class="panel stat"><small>${k}</small><strong>${v}</strong></div>`).join("")}</div>
    <h3 class="spacer">Submission history (${visible.length})</h3>
    <form class="row" data-form="survey-filter"><label>Overall rating<select name="rating"><option value="">Any</option>${[1,2,3,4,5].map(n=>`<option ${n===Number(filters.rating)?"selected":""}>${n}</option>`).join("")}</select></label>
    <label>From<input type="date" name="from" value="${esc(filters.from)}"></label><label>Through<input type="date" name="to" value="${esc(filters.to)}"></label>
    <button class="primary">Filter</button>${btn("Export CSV","survey-csv","ghost","",!visible.length)}</form>
    ${visible.map(r=>`<details class="panel spacer" style="overflow-wrap:anywhere"><summary>${esc(r.display_name)} · ${esc(r.username)} · ${r.answers.overall}/5 · ${esc(new Date(r.submitted_at).toLocaleString())}</summary>
      <p>${r.evaluations} completed evaluations · ${esc(r.version)}</p>
      ${Object.entries(labels).map(([k,t])=>`<p style="white-space:pre-wrap"><strong>${t}</strong> · ${esc(r.answers[k]??"—")}</p>`).join("")}</details>`).join("")||"<p>No matching responses.</p>"}`};
}

export function surveyCSV(rows) {
  const columns=["display_name","username","submitted_at","version","evaluations",...Object.keys(labels)];
  const cell=v=>{
    const s=String(v??"");
    return '"' + (/^\s*[=+@-]/.test(s)?"'":"") + s.replaceAll('"','""') + '"';
  };
  return [columns,...rows.map(r=>columns.map(k=>r[k]??r.answers[k]))].map(row=>row.map(cell).join(",")).join("\r\n");
}
