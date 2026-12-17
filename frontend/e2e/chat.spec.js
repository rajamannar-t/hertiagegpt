// Run only against the deterministic Phase 4 fixture behind Java, never a live Groq key.
import { expect, test } from '@playwright/test';

async function signup(page, email, name = 'Test learner') {
  await page.getByRole('button', { name: 'Create an account', exact: true }).click();
  await page.getByLabel('Display name').fill(name);
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password', { exact: true }).fill('fixture-only-password-123');
  await page.getByRole('button', { name: 'Create account', exact: true }).click();
  await expect(page.getByText('AI service ready')).toBeVisible();
}

test.beforeEach(async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
  await signup(page, 'e2e-' + crypto.randomUUID() + '@example.test');
});

test('real chat flow, source expansion, bounded follow-up and persistent local history', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('AI service ready')).toBeVisible();
  await expect(page.getByText('188 indexed chunks')).toBeVisible();
  await page.getByRole('button', { name: /Ancient history/ }).click();
  await expect(page.getByRole('textbox', { name: 'Ask a question' })).toHaveValue('Who was Kubja Vishnuvardhana?');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('Fixture answer.', { exact: false })).toBeVisible();
  await expect(page.getByText('1 cited · 1 retrieved')).toBeVisible();
  await page.getByRole('link', { name: 'SOURCE 1' }).click();
  await expect(page.getByText('Fixture evidence.')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Open original source' })).toHaveAttribute('href', 'https://example.org/');

  await page.getByRole('textbox', { name: 'Ask a question' }).fill('Tell me more');
  const sent = page.waitForRequest(req => req.url().endsWith('/api/chat') && req.method() === 'POST');
  await page.getByRole('textbox', { name: 'Ask a question' }).press('Enter');
  expect((await sent).postDataJSON().history).toEqual([{ query: 'Who was Kubja Vishnuvardhana?', citedTitles: ['Fixture record'] }]);
  await expect(page.getByRole('article', { name: 'HeritageGPT answer' })).toHaveCount(2);
  await page.reload();
  await expect(page.getByRole('article', { name: 'HeritageGPT answer' })).toHaveCount(2);
  await page.getByRole('button', { name: 'New conversation', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Explore Andhra Pradesh’s heritage.' })).toBeVisible();
  await page.getByRole('button', { name: 'Open conversation: Who was Kubja Vishnuvardhana?', exact: true }).click();
  await expect(page.getByRole('article', { name: 'HeritageGPT answer' })).toHaveCount(2);
});

test('Telugu and filters reach the API; unavailable and no-evidence states stay distinct', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Answer language').selectOption('telugu');
  await page.getByRole('button', { name: 'Filters' }).click();
  await page.getByLabel('District').fill('Guntur');
  await page.getByLabel('Category').fill('History');
  await page.getByLabel('Retrieved sources').selectOption('3');
  await page.getByLabel('Travel itinerary').check();
  await page.getByRole('textbox', { name: 'Ask a question' }).fill('బొర్రా గుహలు');
  const sent = page.waitForRequest(req => req.url().endsWith('/api/chat') && req.method() === 'POST');
  await page.getByRole('button', { name: 'Send' }).click();
  expect((await sent).postDataJSON()).toEqual({
    question: 'బొర్రా గుహలు', language: 'telugu', topK: 3,
    filters: { district: 'Guntur', category: 'History' }, history: [], itinerary: true,
  });
  await expect(page.getByText('ఇది పరీక్ష సమాధానం.', { exact: false })).toBeVisible();

  await page.getByLabel('Answer language').selectOption('english');
  await page.getByRole('textbox', { name: 'Ask a question' }).fill('fixture-insufficient');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('Not enough evidence.')).toBeVisible();
  await expect(page.getByText('Insufficient evidence')).toBeVisible();
  await page.getByRole('textbox', { name: 'Ask a question' }).fill('fixture-busy');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toContainText('RAG_UNAVAILABLE');
  await expect(page.getByRole('textbox', { name: 'Ask a question' })).toHaveValue('fixture-busy');
});

test('mobile layout stays within viewport and conversation sidebar opens', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Explore Andhra Pradesh’s heritage.' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole('button', { name: 'Open conversation menu' }).click();
  await expect(page.getByRole('button', { name: 'New conversation', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Close conversation menu' }).click({ position: { x: 380, y: 300 } });
  await expect(page.getByRole('textbox', { name: 'Ask a question' })).toBeVisible();
});

test('account logout and login isolate browser chat history and preserve same-user history', async ({ page }) => {
  const userEmail = await page.locator('.account-summary small').innerText();
  await page.getByRole('textbox', { name: 'Ask a question' }).fill('Private conversation');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('article', { name: 'HeritageGPT answer' })).toHaveCount(1);
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
  await signup(page, 'e2e-second-' + crypto.randomUUID() + '@example.test', 'Second learner');
  await expect(page.getByRole('article', { name: 'HeritageGPT answer' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Open conversation: Private conversation' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible();
  await page.getByLabel('Email address').fill(userEmail);
  await page.getByLabel('Password', { exact: true }).fill('incorrect-password');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('Incorrect email or password');
  await page.getByLabel('Password', { exact: true }).fill('fixture-only-password-123');
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('article', { name: 'HeritageGPT answer' })).toHaveCount(1);
});
