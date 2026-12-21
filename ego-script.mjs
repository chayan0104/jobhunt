import { createTaskSpace } from 'https://esm.run/node:ego';

async function main() {
  const task = await createTaskSpace("jobhunt-research");
  const page = task.page("p1");

  // Read search-links.md to get LinkedIn URL
  const fs = await import('node:fs/promises');
  const searchLinks = await fs.readFile('D:/AI/job-agent/search-links.md', 'utf8');
  const linkedInMatch = searchLinks.match(/\[open\]\((https:\/\/www\.linkedin\.com[^)]+)\)/);
  const linkedInUrl = linkedInMatch ? linkedInMatch[1] : null;

  if (linkedInUrl) {
    console.log('Navigating to LinkedIn...');
    await page.goto(linkedInUrl);
    await page.waitForLoadState();

    const snapshot = await page.snapshot({ scope: "full_page" });
    console.log('LinkedIn snapshot captured');
    await fs.writeFile('D:/AI/job-agent/results/tmp-linkedin-snapshot.json', JSON.stringify(snapshot, null, 2), 'utf8');
  } else {
    console.log('LinkedIn URL not found');
  }

  await task.finish({ keep: [] });
}

main().catch(console.error);