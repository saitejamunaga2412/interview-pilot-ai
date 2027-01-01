import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { MemoryRouter } from 'react-router-dom';
import CareerAdvisor from '../CareerAdvisor';
import { useCareerData } from '../../../hooks/useCareerData';
import API from '../../../services/api';

vi.mock('../../../services/api', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

function CareerHookHarness() {
  const { data, loading, refreshing, error, handleRefresh } = useCareerData();
  if (loading) return <div>hook-loading</div>;
  return (
    <div>
      {error && <div role="alert">{error}</div>}
      <div data-testid="hook-role">{data?.targetRole || 'none'}</div>
      <button onClick={handleRefresh} disabled={refreshing}>
        {refreshing ? 'hook-refreshing' : 'hook-refresh'}
      </button>
    </div>
  );
}

describe('CareerAdvisor & useCareerData (API-04)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it('loads advisor data, triggers /career-intelligence/assessment/trigger, and refreshes without calling /seed', async () => {
    API.get
      .mockResolvedValueOnce({
        data: {
          data: {
            readinessReports: [],
            memoryStats: { placementReadinessScore: 0, resumeScore: 0, strongTopics: [] },
            opportunities: [],
          },
        },
      })
      .mockResolvedValueOnce({
        data: {
          data: {
            readinessReports: [
              {
                company: 'Acme Corp',
                companyReadinessScore: 78,
                missingSkills: ['System Design'],
                daysRequired: 14,
                recommendedPlan: ['Practice distributed caching'],
              },
            ],
            memoryStats: { placementReadinessScore: 78, resumeScore: 80, strongTopics: ['Arrays'] },
            opportunities: [],
          },
        },
      });

    let resolveTrigger;
    API.post.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveTrigger = resolve;
        })
    );

    render(<CareerAdvisor />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Refresh Career Intelligence/i })).toBeInTheDocument();
    });
    expect(screen.queryByText(/Seed Company DB/i)).not.toBeInTheDocument();

    const btn = screen.getByRole('button', { name: /Refresh Career Intelligence/i });
    fireEvent.click(btn);
    // Duplicate click while refreshing must not fire a second trigger
    fireEvent.click(btn);

    expect(API.post).toHaveBeenCalledTimes(1);
    expect(API.post).toHaveBeenCalledWith('/career-intelligence/assessment/trigger');
    expect(API.get).toHaveBeenCalledTimes(1);

    resolveTrigger({ data: { success: true } });

    await waitFor(() => {
      expect(API.get).toHaveBeenCalledTimes(2);
      expect(screen.getByText('Acme Corp')).toBeInTheDocument();
    });
  });

  it('displays error state when CareerAdvisor trigger fails', async () => {
    API.get.mockResolvedValueOnce({ data: { data: { readinessReports: [] } } });
    API.post.mockRejectedValueOnce(new Error('Trigger error'));

    render(<CareerAdvisor />);

    const btn = await screen.findByRole('button', { name: /Refresh Career Intelligence/i });
    fireEvent.click(btn);

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Failed to refresh career intelligence.');
    });
  });

  it('useCareerData refreshes via /career-intelligence/assessment/trigger and handles errors', async () => {
    API.get
      .mockResolvedValueOnce({ data: { data: { targetRole: 'Software Engineer' } } })
      .mockResolvedValueOnce({ data: { data: { targetRole: 'Backend Engineer' } } });
    API.post
      .mockResolvedValueOnce({ data: { data: { targetRole: 'Software Engineer', roadmap: [] } } })
      .mockResolvedValueOnce({ data: { success: true } })
      .mockResolvedValueOnce({ data: { data: { targetRole: 'Backend Engineer', roadmap: [] } } });

    render(
      <MemoryRouter>
        <CareerHookHarness />
      </MemoryRouter>
    );

    expect(await screen.findByTestId('hook-role')).toHaveTextContent('Software Engineer');

    fireEvent.click(screen.getByRole('button', { name: 'hook-refresh' }));

    await waitFor(() => {
      expect(API.post).toHaveBeenCalledWith('/career-intelligence/assessment/trigger');
      expect(screen.getByTestId('hook-role')).toHaveTextContent('Backend Engineer');
    });
  });
});
