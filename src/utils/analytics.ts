export interface ViewerTelemetryParams {
  scene_name?: string;
  build_route?: string;
  action_label?: string;
  piece_count?: string;
}

declare global {
  interface Window {
    ldrawTrack?: (eventName: string, payload?: Record<string, string>) => void;
  }
}

export function trackViewerEvent(eventName: string, params: ViewerTelemetryParams = {}): void {
  try {
    if (typeof window !== 'undefined' && typeof window.ldrawTrack === 'function') {
      const clean: Record<string, string> = {};
      for (const [k, v] of Object.entries(params)) {
        if (v !== undefined && v !== null) {
          clean[k] = String(v);
        }
      }
      window.ldrawTrack(eventName, clean);
    }
  } catch {
    // Ignore telemetry errors
  }
}
