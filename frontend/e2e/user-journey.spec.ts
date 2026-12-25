import { test, expect } from '@playwright/test';
import path from 'path';

const SYNTHETIC_CBC = path.resolve(__dirname, '../../tests/fixtures/synthetic/cbc_sample.pdf');

test('User journey: register, upload synthetic CBC, verify, view detail & trends', async ({ page }) => {
  const email = `e2e_${Date.now()}@lablytics.org`;
  await page.goto('/register');
  await page.getByLabel(/full name/i).fill('E2E Synthetic User');
  await page.getByLabel(/email address/i).fill(email);
  await page.getByLabel(/password/i).fill('SafePass123!');
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: /create account/i }).click();

  await expect(page).toHaveURL(/\/dashboard/);
  await expect(page.getByRole('note')).toContainText('does not diagnose conditions');

  await page.goto('/upload');
  await page.locator('#report-file-input').setInputFiles(SYNTHETIC_CBC);
  await page.getByRole('button', { name: /upload & extract values/i }).click();

  await expect(page).toHaveURL(/\/reports\/.+\/verify/);
  await expect(page.getByText(/Verify Extracted Values/i)).toBeVisible();
  await page.getByRole('button', { name: /confirm & save/i }).click();

  await expect(page).toHaveURL(/\/reports\/[^/]+$/);
  await expect(page.getByText(/Verified on/i)).toBeVisible();

  await page.goto('/trends?test=hemoglobin');
  await expect(page.getByText(/Upload another report to see trends/i)).toBeVisible();
});
