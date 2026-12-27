import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { MemoryRouter } from 'react-router-dom';
import CareerAdvisor from '../CareerAdvisor';
import API from '../../services/api';

vi.mock('../../services/api', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

describe('Active Routed CareerAdvisor Page (API-04)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it('calls POST /career-advisor/roadmap, renders all roadmap fields with AI/Heuristic source, and preserves dashboard sections', async () => {
    API.get.mockResolvedValueOnce({
      data: {
        data: {
          targetRole: 'Backend Engineer',
          careerGoal: { targetRole: 'Backend Engineer', readinessScore: 68 },
          skillAssessment: {
            skills: [
              { name: 'System Design', level: 'Beginner' },
              { name: 'Python', level: 'Advanced' },
            ],
          },
          studyPlan: [
            { topic: 'Caching Strategies', priority: 'High', status: 'Pending', description: 'Learn Redis eviction.' },
          ],
        },
      },
    });

    API.post.mockResolvedValueOnce({
      data: {
        data: {
          targetRole: 'Backend Engineer',
          timelineWeeks: 4,
          readinessScore: 68,
          source: 'ai',
          roadmap: [
            {
              week: '1',
              focus: 'Distributed Caching',
              tasks: ['Implement LRU cache', 'Study Redis TTL patterns'],
              reason: 'Addresses System Design beginner gap.',
            },
          ],
        },
      },
    });

    render(
      <MemoryRouter>
        <CareerAdvisor />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(API.post).toHaveBeenCalledWith('/career-advisor/roadmap', {
        targetRole: 'Backend Engineer',
        timelineWeeks: 4,
      });
    });

    expect(screen.getByText('Personalized Career Roadmap')).toBeInTheDocument();
    expect(screen.getByTestId('roadmap-source-badge')).toHaveTextContent('Source: AI');
    expect(screen.getByText('Week 1')).toBeInTheDocument();
    expect(screen.getByText('Distributed Caching')).toBeInTheDocument();
    expect(screen.getByText('Implement LRU cache')).toBeInTheDocument();
    expect(screen.getByText('Addresses System Design beginner gap.')).toBeInTheDocument();

    // Preserved Career Advisor dashboard sections
    expect(screen.getByText('Profile Skills Assessment')).toBeInTheDocument();
    expect(screen.getByText('Identified Skill Gaps')).toBeInTheDocument();
    expect(screen.getByText('Caching Strategies')).toBeInTheDocument();
  });

  it('awaits assessment trigger before requesting roadmap, prevents duplicate clicks, and renders Heuristic badge', async () => {
    API.get.mockResolvedValueOnce({
      data: {
        data: {
          targetRole: 'ML Engineer',
          skillAssessment: { skills: [] },
        },
      },
    });

    const callOrder = [];
    let resolveTrigger;

    API.post.mockImplementation((url) => {
      callOrder.push(url);
      if (url === '/career-advisor/roadmap' && callOrder.filter((u) => u === '/career-advisor/roadmap').length === 1) {
        return Promise.resolve({
          data: {
            data: {
              targetRole: 'ML Engineer',
              timelineWeeks: 4,
              readinessScore: 40,
              source: 'ai',
              roadmap: [
                { week: '1', focus: 'Initial Plan', tasks: ['Baseline task'], reason: 'Initial reason' },
              ],
            },
          },
        });
      }
      if (url === '/career-intelligence/assessment/trigger') {
        return new Promise((resolve) => {
          resolveTrigger = resolve;
        });
      }
      if (url === '/career-advisor/roadmap') {
        return Promise.resolve({
          data: {
            data: {
              targetRole: 'ML Engineer',
              timelineWeeks: 4,
              readinessScore: 72,
              source: 'heuristic',
              roadmap: [
                { week: '1', focus: 'Refreshed Heuristic Plan', tasks: ['Updated task'], reason: 'Updated readiness' },
              ],
            },
          },
        });
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`));
    });

    render(
      <MemoryRouter>
        <CareerAdvisor />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Initial Plan')).toBeInTheDocument();
    });

    const refreshBtn = screen.getByRole('button', { name: /Refresh Career Intelligence/i });
    fireEvent.click(refreshBtn);
    // Rapid duplicate click must be ignored
    fireEvent.click(refreshBtn);

    expect(callOrder).toEqual(['/career-advisor/roadmap', '/career-intelligence/assessment/trigger']);

    resolveTrigger({
      data: {
        success: true,
        data: {
          advisor: { targetRole: 'ML Engineer', skillAssessment: { skills: [] } },
        },
      },
    });

    await waitFor(() => {
      expect(callOrder).toEqual([
        '/career-advisor/roadmap',
        '/career-intelligence/assessment/trigger',
        '/career-advisor/roadmap',
      ]);
      expect(screen.getByText('Refreshed Heuristic Plan')).toBeInTheDocument();
      expect(screen.getByTestId('roadmap-source-badge')).toHaveTextContent('Source: Heuristic');
    });
  });

  it('does not falsely show a successful refresh when the roadmap API call fails', async () => {
    API.get.mockResolvedValueOnce({
      data: {
        data: {
          targetRole: 'Software Engineer',
          skillAssessment: { skills: [] },
        },
      },
    });

    API.post
      .mockResolvedValueOnce({
        data: {
          data: {
            targetRole: 'Software Engineer',
            timelineWeeks: 4,
            source: 'ai',
            roadmap: [{ week: '1', focus: 'Old Focus', tasks: ['Old Task'], reason: 'Old Reason' }],
          },
        },
      })
      .mockResolvedValueOnce({
        data: {
          success: true,
          data: { advisor: { targetRole: 'Software Engineer', skillAssessment: { skills: [] } } },
        },
      })
      .mockRejectedValueOnce(new Error('Roadmap service unavailable'));

    render(
      <MemoryRouter>
        <CareerAdvisor />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Old Focus')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Refresh Career Intelligence/i }));

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Failed to refresh personalized roadmap.');
    });
    expect(screen.queryByText(/Career intelligence and roadmap refreshed/i)).not.toBeInTheDocument();
    expect(screen.queryByText('Old Focus')).not.toBeInTheDocument();
  });

  it('does not block the dashboard while the personalized roadmap is still loading', async () => {
    API.get.mockResolvedValueOnce({
      data: {
        data: {
          targetRole: 'Backend Engineer',
          careerGoal: { targetRole: 'Backend Engineer', readinessScore: 55 },
          skillAssessment: {
            skills: [{ name: 'Coding', level: 'Intermediate' }],
          },
        },
      },
    });

    let resolveRoadmap;
    API.post.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveRoadmap = resolve;
        })
    );

    render(
      <MemoryRouter>
        <CareerAdvisor />
      </MemoryRouter>
    );

    // Dashboard sections render immediately while roadmap is still loading
    await waitFor(() => {
      expect(screen.getByText('Profile Skills Assessment')).toBeInTheDocument();
    });
    expect(screen.getAllByText('Coding').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByTestId('roadmap-loading')).toBeInTheDocument();

    resolveRoadmap({
      data: {
        data: {
          targetRole: 'Backend Engineer',
          timelineWeeks: 4,
          readinessScore: 55,
          source: 'heuristic',
          roadmap: [{ week: '1', focus: 'Loaded Focus', tasks: ['Task 1'], reason: 'Loaded reason' }],
        },
      },
    });

    await waitFor(() => {
      expect(screen.getByText('Loaded Focus')).toBeInTheDocument();
    });
  });

  it('ignores stale responses and errors from an older roadmap request that finishes after refresh', async () => {
    API.get.mockResolvedValueOnce({
      data: {
        data: {
          targetRole: 'Backend Engineer',
          careerGoal: { targetRole: 'Backend Engineer', readinessScore: 60 },
          skillAssessment: { skills: [] },
        },
      },
    });

    let rejectInitialRoadmap;
    let roadmapCalls = 0;
    API.post.mockImplementation((url) => {
      if (url === '/career-advisor/roadmap') {
        roadmapCalls += 1;
        if (roadmapCalls === 1) {
          return new Promise((_, reject) => {
            rejectInitialRoadmap = reject;
          });
        }
        return Promise.resolve({
          data: {
            data: {
              targetRole: 'Backend Engineer',
              timelineWeeks: 4,
              readinessScore: 75,
              source: 'ai',
              roadmap: [{ week: '1', focus: 'Refreshed Focus', tasks: ['New Task'], reason: 'Fresh reason' }],
            },
          },
        });
      }
      if (url === '/career-intelligence/assessment/trigger') {
        return Promise.resolve({
          data: {
            success: true,
            data: { advisor: { targetRole: 'Backend Engineer', skillAssessment: { skills: [] } } },
          },
        });
      }
      return Promise.reject(new Error(`Unexpected URL: ${url}`));
    });

    render(
      <MemoryRouter>
        <CareerAdvisor />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByTestId('roadmap-loading')).toBeInTheDocument();
    });

    // Trigger refresh while initial roadmap request #1 is still in flight
    fireEvent.click(screen.getByRole('button', { name: /Refresh Career Intelligence/i }));

    await waitFor(() => {
      expect(screen.getByText('Refreshed Focus')).toBeInTheDocument();
    });

    // Now stale request #1 fails; UI must ignore its error and keep Refreshed Focus
    rejectInitialRoadmap(new Error('Stale request failed'));
    await Promise.resolve();
    await Promise.resolve();

    expect(screen.getByText('Refreshed Focus')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.queryByTestId('roadmap-loading')).not.toBeInTheDocument();
  });
});
