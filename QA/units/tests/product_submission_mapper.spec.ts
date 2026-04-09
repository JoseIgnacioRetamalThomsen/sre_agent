import { test, expect } from '@playwright/test';
// @ts-ignore
import { mapToProductPayload } from '../../../services/ui_vite/src/utils/product_mapper.js';

test.describe('Product Submission Mapper Unit Test', () => {
  test('should correctly map description and image_url to the specified schema', () => {
    const description = 'My New Product';
    const image_url = 'http://example.com/image.png';
    const is_public = true;
    const structure = 'standalone';

    const payload = mapToProductPayload(description, image_url, is_public, structure);

    expect(payload).toEqual({
      product: {
        object: {
          description: 'My New Product',
          primary_image: 'http://example.com/image.png',
          is_public: true,
          structure: 'standalone'
        }
      }
    });
  });
});
