// Naukri sweep: 9 title families, freshest first, extract visible listings to JSONL
const fs = await import("node:fs/promises");
const OUT = "D:/AI/job-agent/results/sweep-2026-12-17/naukri.jsonl";

const urls = [
  "https://www.naukri.com/devops-engineer-jobs?experience=4&sortby=freshness",
  "https://www.naukri.com/aws-devops-engineer-jobs?experience=4&sortby=freshness",
  "https://www.naukri.com/release-engineer-jobs?experience=4&sortby=freshness",
  "https://www.naukri.com/ci-cd-engineer-jobs?experience=4&sortby=freshness",
  "https://www.naukri.com/devsecops-engineer-jobs?experience=4&sortby=freshness",
  "https://www.naukri.com/site-reliability-engineer-jobs?experience=4&sortby=freshness",
  "https://www.naukri.com/platform-engineer-jobs?experience=4&sortby=freshness",
  "https://www.naukri.com/cloud-infrastructure-engineer-jobs?experience=4&sortby=freshness",
  "https://www.naukri.com/cloud-operations-engineer-jobs?experience=4&sortby=freshness",
];

const extract = () => {
  const cards = [];
  const seen = new Set();
  const anchors = [...document.querySelectorAll('a[href*="/job-listings-"]')];
  const locRe = /^(remote|hybrid|work from home|bangalore\/bengaluru|bangalore|bengaluru|hyderabad|secunderabad|mumbai|navi mumbai|noida|greater noida|gurgaon|gurugram|delhi|new delhi|delhi ncr|ncr|pune|chennai|kolkata|ahmedabad|india|chandigarh|jaipur|indore|kochi|coimbatore|bhubaneswar|nagpur|visakhapatnam|trivandrum|thiruvananthapuram|mohali|dehradun|mysore|goa|Lucknow|kochi)\b/i;
  for (const a of anchors) {
    const url = a.href;
    if (seen.has(url)) continue;
    let card = a.closest("article") || a.closest("div[data-job-id]") || a.closest(".cust-job-tuple") || a.closest(".jobTuple");
    if (!card) {
      let el = a.parentElement;
      for (let i = 0; i < 6 && el; i++) {
        if (/Yrs/.test(el.textContent) && /(ago|Just Now)/i.test(el.textContent)) { card = el; break; }
        el = el.parentElement;
      }
    }
    if (!card) continue;
    seen.add(url);
    const companyA = card.querySelector('a[href*="-jobs-careers-"]');
    const t = card.textContent || "";
    const exp = (t.match(/\d+\s*-\s*\d+\s*Yrs/i) || [])[0] || null;
    const posted = (t.match(/Just Now|\d+\s*(?:days?|hours?)\s*ago|30\+ Days Ago|few hours ago|Posted just now/i) || [])[0] || null;
    const skills = [...card.querySelectorAll("ul li")].map(li => (li.textContent || "").trim()).filter(s => s && s.length <= 40);
    const sal = (t.match(/\d+(?:\.\d+)?\s*-\s*\d+(?:\.\d+)?\s*(?:Lacs|LPA|Lakh)[^.,]*/i) || [])[0] || null;
    const leaves = [...card.querySelectorAll("span,div")].filter(e => e.children.length === 0).map(e => (e.textContent || "").trim()).filter(s => s && s.length < 60 && locRe.test(s));
    cards.push({
      title: (a.textContent || "").trim(),
      url,
      company: companyA ? (companyA.textContent || "").trim() : null,
      exp,
      location: [...new Set(leaves)].slice(0, 3).join(" | ") || null,
      posted, salary: sal,
      skills: skills.slice(0, 8),
      applied: /\bApplied\b/.test(t)
    });
  }
  return cards;
};

const task = await useTaskSpace("job hunt board sweep");
const page = await task.page("p1");
await fs.mkdir("D:/AI/job-agent/results/sweep-2026-12-17", { recursive: true });

for (const u of urls) {
  const fam = u.split("?")[0].split("/").pop();
  try {
    await page.goto(u);
    await page.waitForLoadState("domcontentloaded");
    await page.waitForTimeout(5000);
    // ensure freshest sort: click sort button if it still says Recommended
    const sortLbl = await page.evaluate(() => {
      const b = [...document.querySelectorAll("button")].find(x => /^(Recommended|Freshest|Newest|Relevance)/i.test((x.textContent || "").trim()));
      return b ? (b.textContent || "").trim() : null;
    });
    if (sortLbl && !/freshest|newest/i.test(sortLbl)) {
      try {
        await page.click('button:has-text("Recommended")');
        await page.waitForTimeout(1200);
        await page.click('text=Freshest');
        await page.waitForTimeout(3500);
      } catch (e) { /* sort click optional */ }
    }
    const rows = await page.evaluate(extract);
    const lines = rows.map(r => JSON.stringify({ source: "naukri", family: fam, ...r }));
    if (lines.length) await fs.appendFile(OUT, lines.join("\n") + "\n");
    console.log(fam + ": " + rows.length);
  } catch (e) {
    console.log("ERR " + fam + " :: " + (e && e.message));
  }
}
await finish({ keep: true });
console.log("DONE naukri");
