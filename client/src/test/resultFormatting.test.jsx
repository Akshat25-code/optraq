import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import CodeResultPanel from '@/features/optimization/components/OptimizerOutput/CodeResultPanel';
import { sanitizeProfessional as sanitizeFeatureText } from '@/components/layout/FeaturePageLayout';

describe('CodeResultPanel and OPTRAQ output formatting', () => {
  it('renders OPTRAQ Engineering Delta and preserves Python dunder identifiers', () => {
    const sanitizePreserve = (text) =>
      String(text)
        .replace(/\*\*([^*\n]+)\*\*/g, '$1')
        .replace(/(^|\s)\*([^*\n]+)\*(?=\s|[.,;:!?]|$)/g, '$1$2')
        .replace(/`{1,3}/g, '')
        .trim();

    render(
      <CodeResultPanel
        task="optimization"
        outCode={'class SimulatedAnnealing:\n    def __init__(self):\n        pass'}
        copied={false}
        setCopied={vi.fn()}
        handleRunCode={vi.fn()}
        isRunning={false}
        handleComparePerformance={vi.fn()}
        isComparing={false}
        quickMetrics={{
          originalLines: 104,
          optimizedLines: 96,
          lineReductionPct: 8,
          originalChars: 2920,
          optimizedChars: 2650,
          charReductionPct: 9,
          timeComplexityBefore: 'O(n^2)',
          timeComplexityAfter: 'O(n)',
        }}
        runCompare={null}
        perfHistory={[]}
        outExplanation={'Hotspot `def __init__` optimized with `my_var` preserved.'}
        professionalMode={true}
        setProfessionalMode={vi.fn()}
        sanitizeProfessional={sanitizePreserve}
        cleanExplanationText={(s) => s}
        runResult={null}
        handleAutoFix={vi.fn()}
        isOptimizing={false}
        inspection={{ score: 78, optimized: { score: 86 }, severity_counts: { total: 2 }, optimized_counts: { total: 0 } }}
        complexityReport={{ grade: 'B' }}
        lastTokens={{ provider: 'optraq-ast-keys-missing' }}
      />
    );

    expect(screen.getByText('OPTRAQ Optimized Output')).toBeInTheDocument();
    expect(screen.getByText('OPTRAQ Engineering Delta')).toBeInTheDocument();
    expect(screen.getAllByText('OPTRAQ Deterministic AST Engine').length).toBeGreaterThan(0);
    expect(screen.getAllByText(/def __init__/).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/my_var/)).toBeInTheDocument();
    expect(screen.queryByText(/DEV FAKE/i)).not.toBeInTheDocument();
    expect(sanitizeFeatureText('### OPTRAQ\nCheck `def __init__(self, max_iter)`')).toContain('def __init__(self, max_iter)');
  });
});
