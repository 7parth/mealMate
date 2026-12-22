import { expect, test } from '@playwright/test';

test.describe('Agent vs Manual Action Flow Source', () => {
  test('typed agent request starts action flow when enabled, cart Undo starts no flow, and flow-off updates instantly without step card', async ({
    page,
  }) => {
    await page.route('**/api/health', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', llm_provider: 'none', demo_mode: false }),
      });
    });

    await page.route('**/api/dabba/availability', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ demo: true, live_mcp: false }),
      });
    });

    await page.route('**/api/swiggy-mcp/status', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ connected: false, replay: false }),
      });
    });

    await page.route('**/api/sessions', async (route) => {
      if (route.request().method() === 'POST') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ session_id: 'pw-flow-1', language: 'en-IN', status: 'active' }),
        });
        return;
      }
      await route.continue();
    });

    await page.route('**/api/sessions/pw-flow-1', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ session_id: 'pw-flow-1', language: 'en-IN', status: 'active' }),
      });
    });

    await page.route('**/api/menu**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          items: [
            {
              listing_id: 101,
              dish: 'Veg Biryani',
              restaurant: 'Spice Garden',
              cuisine: 'Hyderabadi',
              diet: 'veg',
              spice: 'medium',
              rating: 4.4,
              eta_minutes: 32,
              total_rupees: 181,
              food_rupees: 155,
              delivery_rupees: 20,
              platform_fee_rupees: 5,
              packaging_rupees: 8,
              tax_rupees: 7.75,
              discount_rupees: 15,
            },
          ],
          cuisines: ['Hyderabadi'],
        }),
      });
    });

    await page.route('**/api/recommender/**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ recommendations: [] }),
      });
    });

    await page.route('**/api/chat', async (route) => {
      const payload = route.request().postDataJSON() as { message: string };
      const msg = payload.message.toLowerCase();

      if (msg === 'undo') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            session_id: 'pw-flow-1',
            lang: 'en-IN',
            response_text: 'Removed Veg Biryani from your cart.',
            search_results: [],
            cart: [],
            pending_confirmation: false,
            order_placed: false,
            order_id: null,
            state_snapshot: { mode: 'food_order' },
          }),
        });
        return;
      }

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          session_id: 'pw-flow-1',
          lang: 'en-IN',
          response_text: 'Added 1 × Veg Biryani from Spice Garden — ₹181.',
          search_results: [],
          cart: [
            {
              listing_id: 101,
              dish_name: 'Veg Biryani',
              restaurant_name: 'Spice Garden',
              platform: 'swiggy',
              quantity: 1,
              unit_total_rupees: 181,
              line_total_rupees: 181,
            },
          ],
          pending_confirmation: false,
          order_placed: false,
          order_id: null,
          state_snapshot: { mode: 'food_order' },
        }),
      });
    });

    await page.goto('/assistant');

    // 1. Typed agent request with AI Action Flow ON -> starts flow step card
    await page.getByRole('button', { name: 'Open AI Assistant' }).click();
    const input = page.getByLabel(/food request/i);
    await input.fill('add veg biryani');
    await input.press('Enter');

    await expect(page.getByText('Clicking + ADD (Veg Biryani)')).toBeVisible();
    await expect(page.getByText('1× Veg Biryani')).toBeVisible();

    // 2. Manual click on Cart Undo -> must NOT start flow or show step card
    await page.getByRole('button', { name: 'Undo', exact: true }).click();
    await expect(page.getByText('Add an item first')).toBeVisible();
    await expect(page.getByText('AI working on menu...')).toHaveCount(0);
    await expect(page.getByText('Heard "undo"')).toHaveCount(0);

    // 3. Turn AI Action Flow OFF -> typed request updates cart instantly with NO step card
    await page.getByRole('button', { name: 'Open AI Assistant' }).click();
    const flowSwitch = page.getByRole('switch');
    await flowSwitch.click();
    await expect(flowSwitch).toHaveAttribute('aria-checked', 'false');

    await page.getByLabel(/food request/i).fill('add veg biryani');
    await page.getByLabel(/food request/i).press('Enter');

    await expect(page.getByText('1× Veg Biryani')).toBeVisible();
    await expect(page.getByText('Heard "add veg biryani"')).toHaveCount(0);
    await expect(page.getByText('Clicking + ADD (Veg Biryani)')).toHaveCount(0);
  });
});
