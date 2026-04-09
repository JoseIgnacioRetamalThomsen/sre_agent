import { test, expect } from '@playwright/test';
import axios from 'axios';

test.describe('Architectural Interfaces E2E Validation', () => {

  const GATEWAY_URL = 'http://localhost:48000';
  const JAEGER_URL = 'http://localhost:46686';

  test('User intent should flow from Interpreter Gateway to Validation Agent', async () => {
    test.setTimeout(120000); // 2 minutes
    // 1. Submit intent to Gateway
    const intent = "Check SLO compliance for Payment Service";
    const response = await axios.post(`${GATEWAY_URL}/intent`, {
      intent: intent
    });
    
    expect(response.status).toBe(202);
    const taskId = response.data.task_id;
    expect(taskId).toBeDefined();

    // 2. Wait for traces to be processed (with retry loop)
    const servicesToValidate = ['validation-agent', 'mock-jira-agent', 'code-investigator'];
    let sharedTraceId: string | null = null;
    
    for (const service of servicesToValidate) {
        let tracesResponse;
        for (let i = 0; i < 12; i++) {
            await new Promise(resolve => setTimeout(resolve, 10000));
            tracesResponse = await axios.get(`${JAEGER_URL}/api/traces`, {
                params: { 
                    service: service,
                    tags: `{"task_id": "${taskId}"}`
                }
            });
            if (tracesResponse.data.data.length > 0) break;
            console.log(`Retry ${i+1}: Trace not found for task ${taskId} in service ${service}`);
        }

        expect(tracesResponse.status).toBe(200);
        expect(tracesResponse.data.data.length).toBeGreaterThan(0);
        
        const trace = tracesResponse.data.data[0];
        const currentTraceId = trace.traceID;
        
        if (sharedTraceId === null) {
            sharedTraceId = currentTraceId;
            console.log(`Initial Trace ID captured: ${sharedTraceId}`);
        } else {
            expect(currentTraceId).toBe(sharedTraceId);
            console.log(`Verified Trace ID consistency for service: ${service}`);
        }

        if (service === 'validation-agent') {
            const span = tracesResponse.data.data[0].spans.find(s => s.operationName === 'validate_intent');
            expect(span).toBeDefined();
            
            const tags = span.tags;
            const statusTag = tags.find(t => t.key === 'validation.status');
            const checksCountTag = tags.find(t => t.key === 'validation.checks_count');
            const alertLevelTag = tags.find(t => t.key === 'validation.alert_level');

            expect(statusTag.value).toBe('failed');
            expect(checksCountTag.value).toBe(2);
            expect(alertLevelTag.value).toBe('High');
            
            console.log("Verified 'validate_intent' span with validation metadata in Validation Agent");
        }
        
        if (service === 'code-investigator') {
            const span = tracesResponse.data.data[0].spans.find(s => s.operationName === 'code_triage_incident');
            expect(span).toBeDefined();
            
            // Validate Codebase Investigator Metadata in Span Tags
            const tags = span.tags;
            const statusTag = tags.find(t => t.key === 'investigation.status');
            const summaryTag = tags.find(t => t.key === 'investigation.summary');
            const turnCountTag = tags.find(t => t.key === 'investigation.turn_count');
            const locationsCountTag = tags.find(t => t.key === 'investigation.relevant_locations_count');
            const fixStepsCountTag = tags.find(t => t.key === 'investigation.fix_plan_steps_count');
            const reasoningTag = tags.find(t => t.key === 'investigation.first_location.reasoning');

            expect(['SUCCESS', 'RECOVERY_PARTIAL']).toContain(statusTag.value);
            expect(summaryTag.value).toContain('Analyzed');
            expect(turnCountTag.value).toBeLessThanOrEqual(10);
            expect(turnCountTag.value).toBeGreaterThan(0);
            expect(locationsCountTag.value).toBe(1);
            expect(fixStepsCountTag.value).toBe(1);
            expect(reasoningTag.value.length).toBeGreaterThan(0);
            
            console.log("Verified 'code_triage_incident' span with full metadata in Code Investigator");
        }
        
        console.log(`Verified trace for service: ${service}`);
    }
  });
});
