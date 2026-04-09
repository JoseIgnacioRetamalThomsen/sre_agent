import { WebTracerProvider } from '@opentelemetry/sdk-trace-web';
import { SimpleSpanProcessor, ConsoleSpanExporter } from '@opentelemetry/sdk-trace-base';
import { OTLPTraceExporter } from '@opentelemetry/exporter-trace-otlp-http';
import { 
  LoggerProvider, 
  SimpleLogRecordProcessor,
  ConsoleLogRecordExporter
} from '@opentelemetry/sdk-logs';
import { OTLPLogExporter } from '@opentelemetry/exporter-logs-otlp-http';
import { registerInstrumentations } from '@opentelemetry/instrumentation';
import { XMLHttpRequestInstrumentation } from '@opentelemetry/instrumentation-xml-http-request';
import { FetchInstrumentation } from '@opentelemetry/instrumentation-fetch';
import { ZoneContextManager } from '@opentelemetry/context-zone';
import { Resource } from '@opentelemetry/resources';
import { logs } from '@opentelemetry/api-logs';

import { WebTracerProvider } from '@opentelemetry/sdk-trace-web';
import { SimpleSpanProcessor, ConsoleSpanExporter } from '@opentelemetry/sdk-trace-base';
import { OTLPTraceExporter } from '@opentelemetry/exporter-trace-otlp-http';
import { 
  LoggerProvider, 
  SimpleLogRecordProcessor,
  ConsoleLogRecordExporter
} from '@opentelemetry/sdk-logs';
import { OTLPLogExporter } from '@opentelemetry/exporter-logs-otlp-http';
import { registerInstrumentations } from '@opentelemetry/instrumentation';
import { XMLHttpRequestInstrumentation } from '@opentelemetry/instrumentation-xml-http-request';
import { FetchInstrumentation } from '@opentelemetry/instrumentation-fetch';
import { ZoneContextManager } from '@opentelemetry/context-zone';
import { Resource } from '@opentelemetry/resources';
import { logs } from '@opentelemetry/api-logs';
import { propagation } from '@opentelemetry/api';
import { W3CTraceContextPropagator, CompositePropagator } from '@opentelemetry/core';
import { B3Propagator } from '@opentelemetry/propagator-b3';

console.log('OTEL Initialization...');
export let provider: WebTracerProvider;

try {
    const resource = new Resource({
      'service.name': 'ui-vite',
    });

    // Trace Setup
    provider = new WebTracerProvider({ resource });
    // Redirect to Interpreter Gateway Proxy
    const gatewayUrl = `${window.location.protocol}//${window.location.hostname}:48000`;

    provider.addSpanProcessor(new SimpleSpanProcessor(new OTLPTraceExporter({
      url: `${gatewayUrl}/v1/traces`,
    })));
    provider.addSpanProcessor(new SimpleSpanProcessor(new ConsoleSpanExporter()));

    provider.register({
      contextManager: new ZoneContextManager(),
      propagator: new W3CTraceContextPropagator(),
    });

    // Set global propagator for manual usage if needed
    propagation.setGlobalPropagator(new W3CTraceContextPropagator());

    // Log Setup
    if (import.meta.env.VITE_ENABLE_LOKI_LOGGING === 'true') {
        console.log('OTEL Log Setup Enabled');
        const loggerProvider = new LoggerProvider({ resource });
        loggerProvider.addLogRecordProcessor(
          new SimpleLogRecordProcessor(new OTLPLogExporter({
            url: `${gatewayUrl}/v1/logs`,
          }))
        );
        loggerProvider.addLogRecordProcessor(new SimpleLogRecordProcessor(new ConsoleLogRecordExporter()));

        // Global logger provider
        logs.setGlobalLoggerProvider(loggerProvider);
    } else {
        console.log('OTEL Log Setup Disabled (Feature Flag: VITE_ENABLE_LOKI_LOGGING)');
    }

    registerInstrumentations({
      instrumentations: [
        new XMLHttpRequestInstrumentation({
            propagateTraceHeaderCorsUrls: [/.*/],
        }),
        new FetchInstrumentation({
            propagateTraceHeaderCorsUrls: [/.*/],
        }),
      ],
    });

    const tracer = provider.getTracer('ui-vite-init');
    const initSpan = tracer.startSpan('ui-initialization');
    initSpan.end();

    console.log('OTEL Registered with Traces and Logs');
} catch (err) {
    console.error('OTEL Setup Failed:', err);
}
