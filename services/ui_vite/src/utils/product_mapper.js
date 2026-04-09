/**
 * Maps product data to the payload schema required by the backend.
 * 
 * @param {string} description - The product description provided by the user.
 * @param {string} primary_image - The absolute URL of the primary image.
 * @param {boolean} is_public - Whether the product is public (default: true).
 * @param {string} structure - The structure of the product (default: 'standalone').
 * @returns {object} The mapped payload.
 */
export function mapToProductPayload(description, primary_image, is_public = true, structure = 'standalone') {
  return {
    product: {
      object: {
        description: description,
        primary_image: primary_image,
        is_public: is_public,
        structure: structure
      }
    }
  };
}
