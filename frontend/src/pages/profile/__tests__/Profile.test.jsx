import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, waitFor, cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import { MemoryRouter } from 'react-router-dom';
import Profile from '../Profile';
import API from '../../../services/api';

vi.mock('../../../services/api', () => ({
  default: {
    get: vi.fn(),
    put: vi.fn(),
    post: vi.fn(),
  },
}));

vi.mock('../../../components/ui/Toast', () => ({
  useToast: () => ({
    addToast: vi.fn(),
    showToast: vi.fn(),
  }),
}));

vi.mock('../../../utils/useAuthenticatedMedia', () => ({
  useAuthenticatedMediaUrl: vi.fn((rawUrl) => ({
    url: rawUrl ? 'blob:http://localhost/mock-profile-photo' : null,
    loading: false,
    error: null,
  })),
  downloadAuthenticatedMedia: vi.fn(),
}));

vi.mock('../../../components/profile/ProfilePhotoModal', () => ({
  default: () => null,
}));

vi.mock('../../../components/profile/ResumeUpload', () => ({
  default: () => <div data-testid="mock-resume-upload" />,
}));

function mockProfileApis(profilePhoto = null) {
  API.get.mockImplementation((url) => {
    if (url === '/profile') {
      return Promise.resolve({
        data: {
          success: true,
          data: {
            user: {
              name: 'Sarah Connor',
              email: 'sarah@example.com',
              profilePhoto,
              academic: { college: 'MIT', branch: 'CS', graduationYear: 2026, cgpa: '9.4' },
              career: { targetRole: 'Full Stack Engineer', targetCompanies: ['Google'] },
              placementProfile: { skills: ['Python', 'React'] },
            },
            completion: { percentage: 80 },
          },
        },
      });
    }
    return Promise.resolve({ data: { success: true, data: {} } });
  });
}

describe('Profile Page (useAuthenticatedMediaUrl scope regression)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    cleanup();
  });

  it('renders Candidate Profile without crashing when user has no profilePhoto', async () => {
    mockProfileApis(null);

    render(
      <MemoryRouter>
        <Profile />
      </MemoryRouter>
    );

    expect(await screen.findByRole('heading', { name: 'Candidate Profile' })).toBeInTheDocument();
    expect(screen.queryByAltText('Sarah Connor')).not.toBeInTheDocument();
  });

  it('renders Candidate Profile and authenticated avatar when user has a profilePhoto', async () => {
    mockProfileApis('/api/profile/media/photos/user1_avatar.png');

    render(
      <MemoryRouter>
        <Profile />
      </MemoryRouter>
    );

    expect(await screen.findByRole('heading', { name: 'Candidate Profile' })).toBeInTheDocument();
    await waitFor(() => {
      const img = screen.getByAltText('Sarah Connor');
      expect(img).toHaveAttribute('src', 'blob:http://localhost/mock-profile-photo');
    });
  });
});
