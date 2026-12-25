import { test, expect } from '@playwright/test';

const ADMIN_EMAIL = process.env.SEED_ADMIN_EMAIL || 'admin@lablytics.org';
const ADMIN_PASSWORD = process.env.SEED_ADMIN_PASSWORD || '';

test('Admin journey: sign in, view aggregated dashboard, parsers, model card & audit logs', async ({ page }) => {
  test.skip(!ADMIN_PASSWORD, 'Set SEED_ADMIN_PASSWORD to run admin E2E test.');

  await page.goto('/login');
  await page.getByLabel(/email address/i).fill(ADMIN_EMAIL);
  await page.getByLabel(/password/i).fill(ADMIN_PASSWORD);
  await page.getByRole('button', { name: /sign in/i }).click();

  await expect(page).toHaveURL(/\/admin/);
  await expect(page.getByText(/OCR Success Rate/i)).toBeVisible();

  await page.getByRole('link', { name: /parsers & synonyms/i }).click();
  await expect(page.getByText(/CBC — Complete Blood Count/i)).toBeVisible();

  await page.getByRole('link', { name: /ml models/i }).click();
  await expect(page.getByText(/Model Card/i)).toBeVisible();

  await page.getByRole('link', { name: /audit logs/i }).click();
  await expect(page.getByText(/Audit Log Viewer/i)).toBeVisible();
});
