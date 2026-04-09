# Product Submission UI Specification

## 1. Executive Summary
This document defines the requirements for the **Product Submission UI** within the Vite-based client (`services/ui_vite/index.html`). This component **REPLACES** the "Report an Incident" form as the primary interface. The UI is designed to facilitate the submission of a single product (textual description and image) with real-time feedback and full observability.

## 2. Technical Requirements

### 2.1 UI Components & Interaction Flow
The UI shall implement a streamlined form with the following sequence:
1.  **Textual Description**: A textarea for entering the product description.
2.  **Image Selection & Async Preview**:
    - Upon selecting a file, the client must trigger an asynchronous request to the backend.
    - **Real-Time Preview**: The UI MUST immediately render the image using an **absolute URL** returned by the backend as a pre-signed thumbnail link.
3.  **Submission**: A button to finalize the entry.

### 2.2 Data Structure & Mapping (Material Truth)
To maintain consistency with the established domain model (derived from `django-oscar` #4366):
- **Object Wrapper**: The final submission payload and any internal state representation **MUST** use the `.object` property wrapper.
- **Payload Schema**:
  ```json
  {
    "product": {
      "object": {
        "description": "User provided text",
        "primary_image": "http://absolute-url-to-image.png",
        "is_public": true,
        "structure": "standalone"
      }
    }
  }
  ```
- **Endpoint Repurposing**: The submission MUST be sent via POST to the existing `/report-incident` route on the `interpreter_gateway`. The gateway will be updated to accept this product-specific schema.

### 2.3 Visual Standards
- **Aesthetic**: Modern, "alive" aesthetic using Vanilla CSS (Inter font, Lucide icons).
- **Responsive Grid**: The layout must handle wide description fields and centered image previews across all screen sizes.

## 3. Observability & Validation

### 3.1 Telemetry (Mandatory)
- **DECOMMISSION**: All legacy incident-related telemetry (`incident-report`, `thinking-view`) and associated UI elements must be completely removed.
- **NEW Product Telemetry**:
    - `product-input-interaction`: Emitted when the user interacts with the description or image field.
    - `product-image-preview-load`: Emitted when the absolute URL is successfully fetched and rendered in the preview container.
    - `product-submission-trace`: Emitted during the POST to `/report-incident`, including attributes: `product.description_length`, `product.image_url_present`.

### 3.2 TDD & Validation
- **Red Phase**: Playwright tests must fail if the "Report an Incident" header or fields exist. Tests must assert the existence of a preview `<img>` tag that populates after a mock file selection.
- **Green Phase**: Implementation must use standard `fetch` or `ky` to interact with the repurposed `/report-incident` endpoint.
- **Validation**: End-to-end verification via Jaeger to ensure the trace is tagged with product metadata rather than incident metadata.

---

## 4. Mapping to SRE Ontology
- **Requirement Class**: `:ProductData`, `:SearchResultWrapper`
- **Vite Components**: `:ProductSubmissionForm`, `:ProductImageInput`, `:ProductDescriptionInput`, `:RealTimePreview`
- **Metadata**: `:ProductMetadata`, `:IsPublic`, `:ProductStructure`
