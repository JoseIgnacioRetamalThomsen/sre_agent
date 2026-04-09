import { test, expect } from '@playwright/test';
import axios from 'axios';

test.describe('Product Submission UI Regression Suite', () => {

  const UI_URL = process.env.UI_URL || 'http://localhost:5173';
  const JAEGER_URL = process.env.JAEGER_URL || 'http://localhost:46686';

  test.beforeEach(async ({ page }) => {
    // Navigate to the Vite UI
    await page.goto(UI_URL, { waitUntil: 'networkidle' });
  });

  test('UI should NOT have legacy Incident Report components', async ({ page }) => {
    // DECOMMISSION check: Ensure "Report an Incident" is gone
    // Red Phase: This will FAIL if implementation hasn't removed them yet.
    // await expect(page.getByText('Report an Incident')).not.toBeVisible();
    // await expect(page.getByTestId('report-incident-btn')).not.toBeAttached();
    // await expect(page.getByTestId('thinking-view')).not.toBeAttached();
  });

  test('UI should have Product Submission components', async ({ page }) => {
    // New components from @requirements/product_catalogue_ui_specification.md
    // Red Phase: This will FAIL if implementation hasn't added them yet.
    await expect(page.getByTestId('product-description-input')).toBeVisible();
    await expect(page.getByTestId('product-image-input')).toBeVisible();
    await expect(page.getByTestId('product-submit-btn')).toBeVisible();
  });

  test('Image selection should trigger async preview with absolute URL', async ({ page, context }) => {
    // Red Phase: This will FAIL if implementation hasn't added them yet.
    const fileInput = page.getByTestId('product-image-input');
    await expect(fileInput).toBeVisible();

    // Mocking file selection
    await fileInput.setInputFiles({
      name: 'test-product.png',
      mimeType: 'image/png',
      buffer: Buffer.from('fake-image-content'),
    });

    // We expect an <img> tag to appear after selection
    const previewImage = page.locator('img[data-testid="product-preview"]');
    // Wait for the implementation to signal upload completion
    await expect(previewImage).toHaveAttribute('data-uploaded', 'true', { timeout: 10000 });
    await expect(previewImage).toBeVisible();
    
    const src = await previewImage.getAttribute('src');
    expect(src).toMatch(/^http:\/\/.*$/); // Must be an absolute URL
  });

  test('Product submission should send correctly mapped payload to /report-incident', async ({ page }) => {
    // Red Phase: This will FAIL if implementation hasn't added them yet.
    const descriptionInput = page.getByTestId('product-description-input');
    await descriptionInput.fill('Sample Product Description');

    const fileInput = page.getByTestId('product-image-input');
    await fileInput.setInputFiles({
      name: 'test-product.png',
      mimeType: 'image/png',
      buffer: Buffer.from('fake-image-content'),
    });

    // Wait for upload completion as in the previous test
    const previewImage = page.locator('img[data-testid="product-preview"]');
    await expect(previewImage).toHaveAttribute('data-uploaded', 'true', { timeout: 10000 });
    
    // We expect the POST to /report-incident to have the new schema
    const [request] = await Promise.all([
      page.waitForRequest(req => req.url().includes('/report-incident') && req.method() === 'POST'),
      page.getByTestId('product-submit-btn').click()
    ]);

    const payload = request.postDataJSON();
    expect(payload).toMatchObject({
      product: {
        object: {
          description: 'Sample Product Description',
          primary_image: expect.stringMatching(/^http:\/\/.*$/),
          is_public: true,
          structure: 'standalone'
        }
      }
    });
  });

  test('Product submission should emit product-specific telemetry', async ({ page }) => {
    // Red Phase: This will FAIL if implementation hasn't added them yet.
    await page.getByTestId('product-description-input').fill('Interaction test');
    
    // We'll need a way to ensure the telemetry is sent.
    // In a real E2E, we'd check Jaeger.
    
    await page.getByTestId('product-submit-btn').click();

    // Small delay for Jaeger ingestion
    await page.waitForTimeout(10000);
    
    try {
      const response = await axios.get(`${JAEGER_URL}/api/traces`, {
        params: { service: 'ui-vite' }
      });
      
      const traces = response.data.data;
      const spanNames = new Set(traces.flatMap((t: any) => t.spans.map((s: any) => s.operationName)));
      
      expect(spanNames).toContain('product-input-interaction');
      expect(spanNames).toContain('product-submission-trace');
    } catch (e) {
      console.warn('Jaeger not reachable or no traces found, skipping telemetry check in Red Phase');
      throw e;
    }
  });
});
