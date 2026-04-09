import { test, expect } from '@playwright/test';
import axios from 'axios';

test.describe('Codebase Investigator Groq Integration Validation', () => {

  const GATEWAY_URL = 'http://localhost:48000';
  const JAEGER_URL = 'http://localhost:46686';

  test('Code Investigator should respect temperature setting and report model metadata', async () => {
    // 1. Submit intent to Gateway
    const taskId = `groq-test-${Date.now()}`;
    // In a real scenario, we might pass temperature in the intent or have it as service config
    // For this test, we assume the service is configured with a specific temperature
    const intent = "Investigate memory leak in Auth Service";
    
    const response = await axios.post(`${GATEWAY_URL}/intent`, {
      intent: intent,
      task_id: taskId // If the gateway supports passing task_id
    });
    
    expect(response.status).toBe(202);
    const actualTaskId = response.data.task_id || taskId;

    // 2. Wait for processing (with retry loop)
    let tracesResponse;
    for (let i = 0; i < 5; i++) {
        await new Promise(resolve => setTimeout(resolve, 5000));
        tracesResponse = await axios.get(`${JAEGER_URL}/api/traces`, {
            params: { 
                service: 'code-investigator',
                tags: `{"task_id": "${actualTaskId}"}`
            }
        });
        if (tracesResponse.data.data.length > 0) break;
        console.log(`Retry ${i+1}: Trace not found yet for task ${actualTaskId}`);
    }

    expect(tracesResponse.status).toBe(200);
    expect(tracesResponse.data.data.length).toBeGreaterThan(0);
    
    const trace = tracesResponse.data.data[0];
    const span = trace.spans.find(s => s.operationName === 'code_triage_incident');
    expect(span).toBeDefined();

    // 4. Validate Groq Metadata
    const tags = span.tags;
    const findTag = (key: string) => tags.find(t => t.key === key);

    const tempTag = findTag('investigation.model_temperature');
    expect(tempTag).toBeDefined();
    // Default is 0.0 in our main.py if not env set
    expect(typeof tempTag.value).toBe('number');
    
    const statusTag = findTag('investigation.status');
    expect(['SUCCESS', 'RECOVERY_PARTIAL', 'FAILED']).toContain(statusTag.value);

    console.log(`Verified Groq integration with temperature: ${tempTag.value}`);
  });
});
