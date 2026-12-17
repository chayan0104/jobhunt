// LinkedIn sweep: 9 title families, past 14 days, extract visible listings to JSONL
const fs = await import("node:fs/promises");
const OUT = "D:/AI/job-agent/results/sweep-2026-12-17/linkedin.jsonl";

const urls = [
  "https://www.linkedin.com/jobs/search/?keywords=DevOps%20Engineer&location=India&f_TPR=r1209600",
  "https://www.linkedin.com/jobs/search/?keywords=AWS%20DevOps%20Engineer&location=India&f_TPR=r1209600",
  "https://www.linkedin.com/jobs/search/?keywords=Release%20Engineer&location=India&f_TPR=r1209600",
  "https://www.linkedin.com/jobs/search/?keywords=CI%2FCD%20Engineer&location=India&f_TPR=r1209600",
  "https://www.linkedin.com/jobs/search/?keywords=DevSecOps%20Engineer&location=India&f_TPR=r1209600",
  "https://www.linkedin.com/jobs/search/?keywords=Site%20Reliability%20Engineer&location=India&f_TPR=r1209600",
  "https://www.linkedin.com/jobs/search/?keywords=Platform%20Engineer&location=India&f_TPR=r1209600",
  "https://www.linkedin.com/jobs/search/?keywords=Cloud%20Infrastructure%20Engineer&location=India&f_TPR=r1209600",
  "https://www.linkedin.com/jobs/search/?keywords=Cloud%20Operations%20Engineer&location=India&f_TPR=r1209600",
];

const extract = () => {
  const out = [];
  const seen = new Set();
  const cards = [...document.querySelectorAll("div.base-card, div.job-search-card, li.suggestion-name, .jobs-search-results__list-item, div.base-search-card")];
  if (cards.length) {
    for (const c of cards) {
      const a = c.querySelector('a[href*="/jobs/view/"]');
      if (!a) continue;
      const url = (a.href || "").split("?")[0];
      if (seen.has(url)) continue;
      seen.add(url);
      const t = c.textContent || "";
      const company = c.querySelector(".base-search-card__subtitle a, .job-search-card__subtitle a, h4 a");
      const loc = c.querySelector(".job-search-card__location, .base-search-card__metadata");
      const date = c.querySelector("time");
      out.push({
        title: ((c.querySelector("h3, .base-search-card__title") || a).textContent || "").trim(),
        url,
        company: company ? company.textContent.trim() : null,
        location: loc ? loc.textContent.trim() : null,
        posted: date ? (date.getAttribute("datetime") || date.textContent.trim()) : null,
        skills: [],
        applied: /Applied/i.test(t),
      });
    }
  } else {
    // signed-in jobs layout: list items with /jobs/view links
    for (const a of [...document.querySelectorAll('a[href*="/jobs/view/"]')]) {
      const url = (a.href || "").split("?")[0];
      if (seen.has(url)) continue;
      let el = a.closest("li") || a.closest("div");
      for (let i = 0; i < 4 && el; i++) {
        if (/(ago|Apply|Easy Apply)/i.test(el.textContent) && el.textContent.length < 2000) break;
        el = el.parentElement;
      }
      if (!el) continue;
      seen.add(url);
      const t = el.textContent || "";
      out.push({
        title: (a.textContent || "").trim().slice(0, 150),
        url,
        company: null,
        location: (t.match(/[A-Z][a-zA-Z ]+, [A-Za-z ]+/) || [])[0] || null,
        posted: (t.match(/(?:\d+\s*)?(?:minutes?|hours?|days?|weeks?)\s*ago/i) || [])[0] || null,
        skills: [],
        applied: /Applied/i.test(t),
      });
    }
  }
  return out;
};

const task = await useTaskSpace("job hunt board sweep");
const page = await task.page("p2");
await page.goto(urls[0]);
await page.waitForLoadState("domcontentloaded");
await page.waitForTimeout(4000);
const title = await page.title();
console.log("p2 title: " + title);
const isLogin = /login|signin|authwall/i.test(await page.url()) || /sign in/i.test(title);
console.log("LOGIN_WALL=" + isLogin);

if (!isLogin) {
  for (const u of urls) {
    const fam = decodeURIComponent(u.match(/keywords=([^&]+)/)[1]);
    try {
      await page.goto(u);
      await page.waitForLoadState("domcontentloaded");
      await page.waitForTimeout(4000);
      const rows = await page.evaluate(extract);
      const lines = rows.map(r => JSON.stringify({ source: "linkedin", family: fam, ...r }));
      if (lines.length) await fs.appendFile(OUT, lines.join("\n") + "\n");
      console.log(fam + ": " + rows.length);
    } catch (e) {
      console.log("ERR " + fam + " :: " + (e && e.message));
    }
  }
}
await finish({ keep: true });
console.log("DONE linkedin");
