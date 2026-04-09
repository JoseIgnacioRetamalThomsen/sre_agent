/**
 * Telemetry utility for Product Submission UI.
 */
import { trace } from '@opentelemetry/api';

// The TracerProvider is initialized in src/otel.ts, so we just get the tracer here.
const tracer = trace.getTracer('ui-vite-product');

export function emitProductInputInteraction() {
  const span = tracer.startSpan('product-input-interaction');
  span.end();
}

export function emitProductImagePreviewLoad() {
  const span = tracer.startSpan('product-image-preview-load');
  span.end();
}

export function emitProductSubmissionTrace(descriptionLength, imageUrlPresent) {
  const span = tracer.startSpan('product-submission-trace');
  span.setAttribute('product.description_length', descriptionLength);
  span.setAttribute('product.image_url_present', imageUrlPresent);
  span.end();
}
