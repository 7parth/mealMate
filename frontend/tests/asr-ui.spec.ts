import { expect, test } from '@playwright/test';

test.describe('ASR Correction UI & Undo Affordance', () => {
  test('shows optimistic bubble, updates to corrected text with heard-text Undo, and resubmits with skip_asr_correction', async ({
    page,
  }) => {
    const chatRequests: Array<{ message: string; skip_asr_correction?: boolean }> = [];

    await page.route('**/api/sessions', async (route) => {
      if (route.request().method() === 'POST') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ session_id: 'pw-sess-1', language: 'en-IN' }),
        });
        return;
      }
      await route.continue();
    });

    await page.route('**/api/sessions/pw-sess-1', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ session_id: 'pw-sess-1', language: 'en-IN' }),
      });
    });

    await page.route('**/api/menu/**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ items: [], cuisines: [] }),
      });
    });

    await page.route('**/api/chat', async (route) => {
      const payload = route.request().postDataJSON() as {
        message: string;
        skip_asr_correction?: boolean;
      };
      chatRequests.push(payload);

      if (!payload.skip_asr_correction) {
        // Slight delay so optimistic user bubble is observable
        await new Promise((r) => setTimeout(r, 120));
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            session_id: 'pw-sess-1',
            lang: 'en-IN',
            response_text: 'Found Veg Biryani options under ₹200.',
            search_results: [],
            cart: [],
            pending_confirmation: false,
            order_placed: false,
            order_id: null,
            original_text: 'Which Biryani under 200',
            corrected_text: 'veg biryani under 200',
            edits: [
              { from: 'Which Biryani', to: 'veg biryani', source: 'dish', score: 0.89 },
            ],
            state_snapshot: { mode: 'food_order' },
          }),
        });
      } else {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            session_id: 'pw-sess-1',
            lang: 'en-IN',
            response_text: 'Searching raw query: Which Biryani under 200.',
            search_results: [],
            cart: [],
            pending_confirmation: false,
            order_placed: false,
            order_id: null,
            original_text: 'Which Biryani under 200',
            corrected_text: 'Which Biryani under 200',
            edits: [],
            state_snapshot: { mode: 'food_order' },
          }),
        });
      }
    });

    await page.goto('/assistant');

    // Open the AI bubble if docked, submit optimistic request
    await page.getByRole('button', { name: 'Open AI Assistant' }).click();
    const input = page.getByLabel(/food request/i);
    await input.fill('Which Biryani under 200');
    await input.press('Enter');

    // Re-open the AI bubble to inspect the user caption + Undo affordance
    await expect(page.getByText('Found Veg Biryani options under ₹200.')).toBeVisible();
    await page.getByRole('button', { name: 'Open AI Assistant' }).click();

    await expect(page.getByText('“veg biryani under 200”')).toBeVisible();
    await expect(page.getByText('heard: “Which Biryani under 200”')).toBeVisible();

    // Click Undo -> must resubmit original with skip_asr_correction: true
    await page.getByRole('button', { name: 'Undo' }).click();

    await expect.poll(() => chatRequests.length).toBeGreaterThanOrEqual(2);
    const second = chatRequests[1];
    expect(second.message).toBe('Which Biryani under 200');
    expect(second.skip_asr_correction).toBe(true);
  });
});
