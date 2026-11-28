import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import CodeOptimizer from '@/features/optimization/CodeOptimizerPro';
import AnalysisPage from '@/features/analysis/AnalysisPage';
import WorkspacePage from '@/features/workspace/WorkspacePage';

if (!window.localStorage) {
  const store = {};
  window.localStorage = {
    getItem: (k) => (k in store ? store[k] : null),
    setItem: (k, v) => { store[k] = String(v); },
    removeItem: (k) => { delete store[k]; },
    clear: () => { for (const k of Object.keys(store)) delete store[k]; },
  };
}

const MOCK_USER = { id: 'u1', name: 'Test User', email: 'test@optraq.com' };
const MOCK_AUTH = {
  user: MOCK_USER,
  loading: false,
  login: vi.fn(),
  logout: vi.fn(),
  refresh: vi.fn(),
};

vi.mock('@/contexts/AuthContext', () => ({
  useAuth: () => MOCK_AUTH,
  AuthProvider: ({ children }) => children,
}));

vi.mock('@/components/editor/CodeEditor', () => ({
  default: ({ value, onChange }) => (
    <textarea
      data-testid="mock-editor"
      value={value || ''}
      onChange={(e) => onChange && onChange(e.target.value)}
    />
  ),
}));

vi.mock('@/features/workspace/sections/UnderwaterBubbles', () => ({
  default: () => null,
}));

vi.mock('@/features/onboarding/OnboardingTour', () => ({
  default: () => null,
}));

describe('Lab action buttons dispatch authenticated requests', () => {
  let fetchSpy;

  beforeEach(() => {
    window.localStorage.setItem('access_token', 'test-jwt-token');
    fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation((url) => {
      const s = String(url);
      if (s.includes('/opt-sessions')) {
        return Promise.resolve(new Response(JSON.stringify([]), { status: 200, headers: { 'Content-Type': 'application/json' } }));
      }
      if (s.includes('/supported-languages')) {
        return Promise.resolve(new Response(JSON.stringify({ languages: [{ language: 'Python', metadata: { name: 'Python', is_popular: true } }] }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
      }
      if (s.includes('/analyze-code/stream')) {
        const sse = 'data: {"type":"start","provider":"fake","tokens_in":1}\n\ndata: {"type":"chunk","text":"```python\\nprint(1)\\n```"}\n\ndata: {"type":"done","tokens_out":5,"optimized_code":"print(1)"}\n\n';
        return Promise.resolve(new Response(sse, { status: 200, headers: { 'Content-Type': 'text/event-stream' } }));
      }
      if (s.includes('/analyze-code')) {
        return Promise.resolve(new Response(JSON.stringify({ provider_used: 'fake', result: '{"summary":"ok"}', tokens_in: 1, tokens_out: 2 }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
      }
      return Promise.resolve(new Response(JSON.stringify({ status: 'healthy', ok: true }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    });
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    window.localStorage.clear();
  });

  it('Optimization Lab "Optimize Code" button invokes stream with Authorization Bearer header', async () => {
    render(
      <MemoryRouter initialEntries={['/optimize']}>
        <CodeOptimizer />
      </MemoryRouter>,
    );

    const editor = screen.getAllByTestId('mock-editor')[0];
    fireEvent.change(editor, { target: { value: 'def add(a, b):\n    return a + b' } });

    const btn = await screen.findByRole('button', { name: /Optimize Code/i });
    fireEvent.click(btn);

    await waitFor(() => {
      const streamCall = fetchSpy.mock.calls.find(([u]) => String(u).includes('/analyze-code/stream'));
      expect(streamCall).toBeTruthy();
      expect(streamCall[1].headers.Authorization).toBe('Bearer test-jwt-token');
    });
  });

  it('Feature Lab "Initiate Scan" button triggers analysis with Authorization Bearer header', async () => {
    render(
      <MemoryRouter initialEntries={['/analysis']}>
        <AnalysisPage />
      </MemoryRouter>,
    );

    const scanBtn = await screen.findByRole('button', { name: /Initiate Scan/i });
    fireEvent.click(scanBtn);

    await waitFor(() => {
      const analyzeCall = fetchSpy.mock.calls.find(([u]) => String(u).endsWith('/analyze-code'));
      expect(analyzeCall).toBeTruthy();
      expect(analyzeCall[1].headers.Authorization).toBe('Bearer test-jwt-token');
    });
  });

  it('Workbench "Analyze" button invokes stream with Authorization Bearer header', async () => {
    render(
      <MemoryRouter initialEntries={['/workspace']}>
        <WorkspacePage />
      </MemoryRouter>,
    );

    const editor = screen.getAllByTestId('mock-editor')[0];
    fireEvent.change(editor, { target: { value: 'def sq(n):\n    return n * n' } });

    const analyzeBtn = await screen.findByRole('button', { name: /^Analyze$/i });
    fireEvent.click(analyzeBtn);

    await waitFor(() => {
      const streamCall = fetchSpy.mock.calls.find(([u]) => String(u).includes('/analyze-code/stream'));
      expect(streamCall).toBeTruthy();
      expect(streamCall[1].headers.Authorization).toBe('Bearer test-jwt-token');
    });
  });
});
