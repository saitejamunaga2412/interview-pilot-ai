import { describe, it, expect, afterEach } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';
import '@testing-library/jest-dom/vitest';
import InteractiveVisualizer from '../learning/visualizer/InteractiveVisualizer';
import { Checkbox } from '../ui/Checkbox';
import { Input } from '../ui/Input';
import { Radio } from '../ui/Radio';
import { Select } from '../ui/Select';
import { Switch } from '../ui/Switch';
import { Textarea } from '../ui/Textarea';
import { RetryPanel } from '../ui/RetryPanel';

describe('Targeted ESLint Hook & UI Primitive Regression Tests', () => {
  afterEach(() => {
    cleanup();
  });

  it('InteractiveVisualizer executes hooks unconditionally across null and valid data transitions', () => {
    const { rerender } = render(<InteractiveVisualizer data={null} />);
    expect(screen.queryByText(/Step/i)).not.toBeInTheDocument();

    rerender(
      <InteractiveVisualizer
        data={{
          type: 'array_traversal',
          title: 'Array Stepper',
          steps: [{ description: 'Step 1', array: [1, 2, 3] }],
        }}
      />
    );
    expect(screen.getByText('Array Stepper')).toBeInTheDocument();

    rerender(<InteractiveVisualizer data={null} />);
    expect(screen.queryByText('Array Stepper')).not.toBeInTheDocument();
  });

  it('UI form primitives call React.useId unconditionally when id toggles between provided and omitted', () => {
    const { rerender } = render(
      <div>
        <Checkbox id="cb-1" label="Accept" />
        <Input id="in-1" label="Email" />
        <Radio id="rd-1" label="Option A" />
        <Select id="sl-1" label="Role" options={[{ value: 'swe', label: 'SWE' }]} />
        <Switch id="sw-1" label="Alerts" checked={false} onChange={() => {}} />
        <Textarea id="ta-1" label="Notes" />
      </div>
    );

    expect(screen.getByLabelText('Accept')).toHaveAttribute('id', 'cb-1');
    expect(screen.getByLabelText('Email')).toHaveAttribute('id', 'in-1');
    expect(screen.getByLabelText('Option A')).toHaveAttribute('id', 'rd-1');
    expect(screen.getByLabelText('Role')).toHaveAttribute('id', 'sl-1');
    expect(screen.getByRole('switch')).toHaveAttribute('id', 'sw-1');
    expect(screen.getByLabelText('Notes')).toHaveAttribute('id', 'ta-1');

    rerender(
      <div>
        <Checkbox label="Accept" />
        <Input label="Email" />
        <Radio label="Option A" />
        <Select label="Role" options={[{ value: 'swe', label: 'SWE' }]} />
        <Switch label="Alerts" checked={true} onChange={() => {}} />
        <Textarea label="Notes" />
      </div>
    );

    expect(screen.getByLabelText('Accept').id).toBeTruthy();
    expect(screen.getByLabelText('Email').id).toBeTruthy();
    expect(screen.getByLabelText('Option A').id).toBeTruthy();
    expect(screen.getByLabelText('Role').id).toBeTruthy();
    expect(screen.getByRole('switch').id).toBeTruthy();
    expect(screen.getByLabelText('Notes').id).toBeTruthy();
  });

  it('RetryPanel renders without ReferenceError on cn', () => {
    render(<RetryPanel title="Offline" message="Try again later" />);
    expect(screen.getByText('Offline')).toBeInTheDocument();
    expect(screen.getByText('Try again later')).toBeInTheDocument();
  });
});
