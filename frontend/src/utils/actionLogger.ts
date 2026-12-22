export type ActionLogCategory = 'chat' | 'voice' | 'flow' | 'cart' | 'dabba' | 'mcp';

export interface ActionLogEntry {
  id: number;
  ts: string;
  category: ActionLogCategory;
  action: string;
  data?: Record<string, unknown>;
}

const MAX_LOGS = 200;
let seq = 0;
const logs: ActionLogEntry[] = [];
const listeners = new Set<() => void>();

function notify() {
  listeners.forEach((fn) => {
    try {
      fn();
    } catch {
      /* ignore */
    }
  });
}

export function logFrontendAction(
  category: ActionLogCategory,
  action: string,
  data?: Record<string, unknown>
): void {
  const entry: ActionLogEntry = {
    id: ++seq,
    ts: new Date().toISOString(),
    category,
    action,
    data,
  };
  logs.push(entry);
  if (logs.length > MAX_LOGS) {
    logs.splice(0, logs.length - MAX_LOGS);
  }
  if (typeof console !== 'undefined' && console.info) {
    console.info(`[MealMate:${category}] ${action}`, data ?? '');
  }
  notify();
}

export function getActionLogs(): ActionLogEntry[] {
  return [...logs];
}

export function clearActionLogs(): void {
  logs.length = 0;
  notify();
}

export function subscribeActionLogs(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

if (typeof window !== 'undefined') {
  (window as unknown as { __mealmateLogs?: unknown }).__mealmateLogs = {
    get: getActionLogs,
    clear: clearActionLogs,
  };
}
