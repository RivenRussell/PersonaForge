import { mkdir } from "node:fs/promises";
import path from "node:path";
import { chromium } from "playwright";

const baseUrl = process.env.PERSONAFORGE_VISUAL_URL ?? "http://127.0.0.1:5174";
const outDir = path.resolve(process.cwd(), "test-results", "visual-review");
const tabs = ["Provider", "Import", "Wiki", "Style", "Chat", "Delete"];
const themes = ["light", "dark"];

await mkdir(outDir, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });

const findings = [];

for (const theme of themes) {
  await page.goto(baseUrl);
  await page.evaluate((nextTheme) => {
    localStorage.setItem("personaforge-theme", nextTheme);
    document.documentElement.classList.toggle("dark", nextTheme === "dark");
  }, theme);
  await page.reload();
  await page.waitForLoadState("networkidle");

  for (const tab of tabs) {
    if (tab !== "Provider") {
      await page.getByRole("tab", { name: tab }).click();
    }
    await page.waitForTimeout(150);
    await page.screenshot({ path: path.join(outDir, `${theme}-${tab.toLowerCase()}.png`), fullPage: true });
    findings.push(...(await collectLayoutFindings(page, `${theme}/${tab}`)));
  }
}

await browser.close();

if (findings.length > 0) {
  console.error(findings.join("\n"));
  process.exit(1);
}

console.log(`Captured ${themes.length * tabs.length} screenshots in ${outDir}`);

async function collectLayoutFindings(page, label) {
  return page.evaluate((pageLabel) => {
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;
    const selectors = "button, input, textarea, select, [role='tab'], .ui-card, .dropzone, .composer";
    const issues = [];

    for (const element of document.querySelectorAll(selectors)) {
      const rect = element.getBoundingClientRect();
      const style = window.getComputedStyle(element);
      const visible = rect.width > 0 && rect.height > 0 && style.visibility !== "hidden" && style.display !== "none";
      if (!visible) {
        continue;
      }
      if (rect.width < 0 || rect.height < 0) {
        issues.push(`${pageLabel}: invalid rect on ${describe(element)}`);
      }
      if (rect.left < -2 || rect.right > viewportWidth + 2) {
        issues.push(`${pageLabel}: horizontal overflow on ${describe(element)}`);
      }
      if (rect.top < -200 || rect.top > viewportHeight + 4000) {
        issues.push(`${pageLabel}: suspicious vertical position on ${describe(element)}`);
      }
      if ((element.tagName === "BUTTON" || element.getAttribute("role") === "tab") && rect.height < 28) {
        issues.push(`${pageLabel}: undersized control ${describe(element)}`);
      }
    }

    return issues;
  }, label);
}

function describe(element) {
  const name = element.getAttribute("aria-label") || element.textContent?.trim().replace(/\s+/g, " ").slice(0, 50);
  const role = element.getAttribute("role") || element.tagName.toLowerCase();
  return `${role}${name ? ` "${name}"` : ""}`;
}
