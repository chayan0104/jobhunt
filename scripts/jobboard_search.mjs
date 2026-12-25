import { readFile, writeFile } from "node:fs/promises";

const BOARD_CONFIG = {
  linkedin: {
    host: "linkedin.com",
    href: "/jobs/view/",
    title: ".base-search-card__title",
    company: ".base-search-card__subtitle",
    location: ".job-search-card__location",
    date: "time",
  },
  naukri: {
    host: "naukri.com",
    href: "/job-listings-",
    title: "[class*=title]",
    company: "[class*=company]",
    location: "[class*=location]",
    date: "[class*=posted], time",
  },
  foundit: {
    host: "foundit.in|linkedin.com",
    href: "/(?:job|jobs)/",
    card: ".jdContent",
    title: "[class*=title]",
    company: "[class*=company]",
    location: "[class*=location]",
    date: "[class*=posted], time",
  },
  shine: {
    host: "shine.com",
    href: "/(?:job|jobs)/",
    title: "[class*=title]",
    company: "[class*=company]",
    location: "[class*=location]",
    date: "[class*=posted], time",
  },
  hirist: {
    host: "hirist.com",
    href: "/j/",
    title: "[class*=title]",
    company: "[class*=company]",
    location: "[class*=location]",
    date: "[class*=posted], time",
  },
  indeed: {
    host: "indeed.com",
    href: "/(?:rc/clk|viewjob)|[?&]jk=",
    title: "[class*=jobTitle], h2",
    company: "[class*=company]",
    location: "[class*=location]",
    date: "[class*=date], time",
  },
};

function parseDate(text, now) {
  const raw = (text || "").trim().toLowerCase();
  if (!raw) return null;
  if (/^(today|just now|few hours ago|[0-9]+\s*(hour|minute)s?\s*ago)/.test(raw)) {
    return now;
  }
  if (raw === "yesterday") {
    return new Date(now.getTime() - 86400000);
  }
  const days = raw.match(/([0-9]+)\s*(?:day|days|d)\s*ago/);
  if (days) {
    return new Date(now.getTime() - Number(days[1]) * 86400000);
  }
  const parsed = new Date(raw);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

function isoDate(date) {
  return date ? date.toISOString().slice(0, 10) : "";
}

async function extractPage(page, board, nowIso) {
  const config = BOARD_CONFIG[board];
  return page.evaluate(
    ({ config, board, nowIso }) => {
      const clean = (value) => (value || "").replace(/\s+/g, " ").trim();
      const blocked = /captcha|verification|verify you|login to continue|sign in to continue|unusual traffic/i.test(
        document.body?.innerText || "",
      );
      const hrefPattern = new RegExp(config.href, "i");
      const hostPattern = new RegExp(config.host.replaceAll(".", "\\."), "i");
      const now = new Date(nowIso);
      const parseDate = (text) => {
        const raw = clean(text).toLowerCase().replace(/^posted\s+/, "");
        if (!raw) return null;
        if (/^(today|just now|few hours ago|[0-9]+\s*(hour|minute)s?\s*ago)/.test(raw)) return now;
        if (raw === "yesterday") return new Date(now.getTime() - 86400000);
        const days = raw.match(/([0-9]+)\s*(?:day|days|d)\s*ago/);
        if (days) return new Date(now.getTime() - Number(days[1]) * 86400000);
        const parsed = new Date(raw);
        return Number.isNaN(parsed.getTime()) ? null : parsed;
      };
      const listings = [];
      if (board === "foundit") {
        for (const card of document.querySelectorAll(".cardContainer")) {
          const title = clean(card.querySelector(".jobTitle")?.textContent);
          const id = card.id;
          if (!title || !id) continue;
          const dateText = clean(card.querySelector(".jobAddedTime")?.textContent);
          const posted = parseDate(dateText);
          listings.push({
            title,
            company: clean(card.querySelector(".companyName")?.textContent),
            location: clean(card.querySelector(".details.location")?.textContent),
            url: `https://www.foundit.in/job/${id}`,
            posted: posted ? posted.toISOString().slice(0, 10) : "",
            notes: clean(card.innerText).slice(0, 300),
          });
        }
        return { blocked, pageText: clean(document.body?.innerText || "").slice(0, 500), listings };
      }
      for (const anchor of document.querySelectorAll("a[href]")) {
        const href = anchor.href || "";
        if (!hrefPattern.test(href)) continue;
        try {
          if (!hostPattern.test(new URL(href).hostname)) continue;
        } catch {
          continue;
        }
        let card = config.card
          ? anchor.closest(config.card)
          : anchor.closest("article, li, [role='listitem'], [data-testid]");
        if (!card) {
          let parent = anchor.parentElement;
          for (let i = 0; i < 5 && parent; i += 1) {
            if (parent.querySelectorAll("a[href]").length > 1) break;
            card = parent;
            parent = parent.parentElement;
          }
        }
        card = card || anchor.parentElement || anchor;
        const query = (selector) => card.querySelector(selector);
        let title =
          clean(query(config.title)?.textContent) ||
          clean(anchor.getAttribute("aria-label")) ||
          clean(anchor.textContent);
        if (!title) continue;
        let company = clean(query(config.company)?.textContent);
        let location = clean(query(config.location)?.textContent);
        const dateNode = query(config.date);
        const dateText =
          dateNode?.getAttribute("datetime") ||
          dateNode?.textContent ||
          clean(card.innerText).match(/(?:today|yesterday|[0-9]+\s*(?:day|days|d|hour|hours|minute|minutes)\s*ago)/i)?.[0] ||
          "";
        const posted = parseDate(dateText);
        const text = clean(card.innerText);
        if (board === "hirist") {
          const parts = title.split(/\s+-\s+/);
          if (parts.length > 1) {
            company = parts.shift();
            title = parts.join(" - ");
          }
          const locationMatch = text.match(
            /\d+\s*-\s*\d+\s*yrs\s+(.+?)\s+(?=(?:DevOps|SRE|AWS|Kubernetes|Docker|Linux|CI\/CD|Terraform|Python|MLOps|DataOps|Ansible|Azure|OpenShift|Cloud)\b)/i,
          );
          location = locationMatch?.[1] || "";
        }
        if (board === "foundit") {
          const titleNode = card.querySelector(".jdTitle");
          title = clean(titleNode?.textContent) || title;
          const companyNode = anchor.closest(".srpJdSection")?.querySelector(".companyNameSource");
          company = clean(companyNode?.textContent).replace(/\s*Job source:.*$/i, "");
          const locationMatch = text.match(
            /\d+\s*-\s*\d+\s*Years\s+(.+?)\s+(?:Early Applicant|Posted)/i,
          );
          location = locationMatch?.[1] || "";
        }
        listings.push({
          title,
          company,
          location,
          url: href,
          posted: posted ? posted.toISOString().slice(0, 10) : "",
          notes: text.slice(0, 300),
        });
      }
      return {
        blocked,
        pageText:
          clean(document.body?.innerText || "") ||
          clean(document.documentElement?.outerHTML || "").slice(0, 500),
        listings,
      };
    },
    { config, board, nowIso },
  );
}

async function scanBoard(page, board, row, nowIso) {
  try {
    try {
      await page.goto(row.url);
    } catch (error) {
      if (!/navigation committed/i.test(cleanError(error))) {
        return { status: "skipped", reason: cleanError(error), listings: [] };
      }
    }
    try {
      await page.waitForFunction(
        () => document.readyState === "complete",
        undefined,
        { timeout: 15_000 },
      );
    } catch {
      // Extraction still works when the page committed but a background request stayed open.
    }
    if (board === "naukri") {
      const apiUrl = new URL("https://www.naukri.com/jobapi/v3/search");
      apiUrl.searchParams.set("noOfResults", "20");
      apiUrl.searchParams.set("urlType", "search_by_key_loc");
      apiUrl.searchParams.set("searchType", "adv");
      apiUrl.searchParams.set("keyword", row.title);
      apiUrl.searchParams.set("experience", "4");
      apiUrl.searchParams.set("location", "India");
      const response = await page.fetch(apiUrl.href, {
        headers: {
          appid: "109",
          systemid: "109",
          "Content-Type": "application/json",
          Accept: "application/json",
        },
      });
      if (response.status !== 200) {
        return {
          status: "skipped",
          reason: response.status === 406 ? "verification required" : `Naukri API HTTP ${response.status}`,
          listings: [],
        };
      }
      const data = JSON.parse(response.body);
      const listings = extractNaukri(data, nowIso);
      return { status: "done", listings, pageText: "" };
    }
    const state = await extractPage(page, board, nowIso);
    if (state.blocked) {
      return { status: "skipped", reason: "verification required", listings: [] };
    }

    function extractNaukri(data, nowIso) {
      const listings = [];
      const seen = new Set();
      const now = new Date(nowIso);
      const visit = (node) => {
        if (!node || typeof node !== "object") return;
        if (Array.isArray(node)) {
          node.forEach(visit);
          return;
        }
        const title = String(node.title || node.jobTitle || "").trim();
        const id = String(node.jobId || node.job_id || node.id || "").trim();
        if (title && id && !seen.has(id)) {
          seen.add(id);
          const rawDate = node.createdDate || node.postedDate || node.date;
          let posted = "";
          if (typeof rawDate === "number") {
            posted = new Date(rawDate).toISOString().slice(0, 10);
          } else {
            const parsed = parseDate(String(rawDate || ""), now);
            posted = isoDate(parsed);
          }
          const jdUrl = String(node.jdURL || node.url || "").trim();
          listings.push({
            title,
            company: String(node.companyName || node.company || "").trim(),
            location: String(node.location || node.jobLocation || "").trim(),
            url: jdUrl.startsWith("http") ? jdUrl : `https://www.naukri.com/job-listings-${id}`,
            posted,
            notes: String(node.jobDescription || node.description || "").slice(0, 300),
          });
        }
        Object.values(node).forEach(visit);
      };
      visit(data);
      return listings;
    }
    return {
      status: "done",
      listings: state.listings,
      pageText: state.pageText,
    };
  } catch (error) {
    return { status: "skipped", reason: cleanError(error), listings: [] };
  }
}

function cleanError(error) {
  return String(error?.message || error || "browser error").slice(0, 180);
}

export async function run(planPath, outputPath) {
  const plan = JSON.parse(await readFile(planPath, "utf8"));
  const nowIso = plan.now || new Date().toISOString();
  const results = {
    runId: plan.runId,
    boards: {},
    listings: [],
  };

  for (const board of plan.boards) {
    const task = await createTaskSpace(`jobagent-${plan.runId}-${board.name}`);
    const page = task.page("p1");
    const boardResult = { status: "done", searches: 0, listings: 0, errors: [], debug: [] };
    const seen = new Set();
    for (const row of board.rows) {
      boardResult.searches += 1;
      const scan = await scanBoard(page, board.name, row, nowIso);
      if (scan.status !== "done") {
        boardResult.status = "partial";
        boardResult.errors.push(scan.reason);
        continue;
      }
      if (!scan.listings.length) {
        boardResult.debug.push(scan.pageText);
      }
      for (const listing of scan.listings) {
        const key = listing.url || `${listing.title}|${listing.company}|${listing.location}`;
        if (seen.has(key)) continue;
        seen.add(key);
        results.listings.push({ ...listing, source: board.label });
      }
    }
    boardResult.listings = seen.size;
    if (boardResult.errors.length) boardResult.status = "partial";
    results.boards[board.name] = boardResult;
  }

  await writeFile(outputPath, JSON.stringify(results, null, 2), "utf8");
}
