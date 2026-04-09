import { mapToProductPayload } from '../../src/utils/product_mapper.js';

describe('Product Submission Mapper - Cypress Unit Test', () => {
  it('should correctly map data to payload using fixture', () => {
    cy.fixture('product_submission').then((data) => {
      const payload = mapToProductPayload(
        data.description,
        data.image_url,
        data.is_public,
        data.structure
      );
      expect(payload).to.deep.equal(data.expected_payload);
    });
  });
});
