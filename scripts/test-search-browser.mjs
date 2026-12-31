import { chromium } from 'playwright';

const base = process.argv[2] || 'http://127.0.0.1:4173/student-dz';
const pageUrl = base.replace(/\/$/, '') + '/search.html';
const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({
  viewport: { width: 390, height: 844 },
  deviceScaleFactor: 1,
  isMobile: true,
  hasTouch: true
});
const page = await context.newPage();
let assertions = 0;
function assert(condition, message) {
  assertions += 1;
  if (!condition) throw new Error(message);
}

try {
  await page.goto(pageUrl, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() =>
    document.querySelector('#searchPageStatus')?.textContent.includes('اكتب كلمتين')
  );

  const input = page.locator('#searchPageInput');
  await input.fill('حاسبة المعدل');
  await page.waitForFunction(() =>
    [...document.querySelectorAll('.search-page-result')].some(el => el.textContent.includes('حاسبة المعدل'))
  );
  const calculatorHref = await page.locator('.search-page-result').filter({ hasText: 'حاسبة المعدل' }).first().getAttribute('href');
  assert(calculatorHref?.includes('/tools/average-calculator.html'), 'Arabic search returned an incorrect calculator destination');

  await input.fill('bourse');
  await page.waitForFunction(() =>
    [...document.querySelectorAll('.search-page-result')].some(el => el.textContent.includes('دليل المنحة الجامعية'))
  );
  assert(await page.locator('.search-page-result').count() > 0, 'French synonym search returned no results');

  await input.fill('');
  await page.locator('[data-page-filter="tool"]').click();
  await page.waitForFunction(() => document.querySelector('#searchPageCount')?.textContent.includes('26'));
  assert((await page.locator('.search-page-result').count()) === 12, 'Tool filter did not show the first 12 results');
  assert((await page.locator('#searchPagePagination').innerText()).includes('صفحة 1 من 3'), 'Tool pagination total is incorrect');
  await page.locator('#searchPagePagination [data-page="2"]').click();
  assert((await page.locator('#searchPagePagination').innerText()).includes('صفحة 2 من 3'), 'Pagination did not move to page two');
  assert((await page.locator('.search-page-result').count()) === 12, 'Second page does not contain 12 results');

  const currentUrl = new URL(page.url());
  assert(currentUrl.searchParams.get('type') === 'tool', 'Selected category is not reflected in the URL');
  const layout = await page.evaluate(() => ({
    direction: getComputedStyle(document.documentElement).direction,
    width: document.documentElement.scrollWidth,
    viewport: window.innerWidth,
    ad: Boolean(document.querySelector('#globalAdUnit'))
  }));
  assert(layout.direction === 'rtl', 'Search page is not rendered RTL');
  assert(layout.width <= layout.viewport, 'Horizontal overflow detected');
  assert(!layout.ad, 'Internal noindex search page unexpectedly loads an ad');

  await page.locator('#themeToggle').click();
  assert(await page.locator('html').getAttribute('data-theme') === 'dark', 'Dark mode toggle did not apply');
  await page.locator('#menuToggle').click();
  assert(await page.locator('#mainNav').evaluate(el => el.classList.contains('active')), 'Mobile navigation did not open');
  assert(await page.locator('#menuToggle').getAttribute('aria-expanded') === 'true', 'Mobile menu aria-expanded did not update');
  await page.keyboard.press('Escape');
  assert(!(await page.locator('#mainNav').evaluate(el => el.classList.contains('active'))), 'Escape did not close mobile navigation');

  await page.locator('[data-page-filter="all"]').click();
  await page.waitForFunction(() => document.querySelector('#searchPageCount')?.textContent === '0 نتيجة');
  await page.evaluate(async () => {
    const registration = await navigator.serviceWorker.ready;
    if (!registration.active) throw new Error('Service worker is not active');
  });
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));
  await context.setOffline(true);
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() =>
    document.querySelector('#searchPageStatus')?.textContent.includes('اكتب كلمتين')
  );
  await input.fill('bourse');
  await page.waitForFunction(() =>
    [...document.querySelectorAll('.search-page-result')].some(el => el.textContent.includes('دليل المنحة الجامعية'))
  );
  assert(await page.locator('.search-page-result').count() > 0, 'Cached offline French search did not return results');

  console.log('PASS: ' + assertions + ' browser assertions (Arabic/French search, filtering, pagination, RTL, mobile menu, dark mode, offline PWA)');
} finally {
  await browser.close();
}
