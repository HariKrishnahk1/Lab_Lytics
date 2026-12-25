import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import { DisclaimerBanner } from '../components/DisclaimerBanner';
import { StatusBadge } from '../components/StatusBadge';
import { LandingPage } from '../pages/LandingPage';
import { I18nProvider } from '../context/I18nContext';
import { MEDICAL_DISCLAIMER } from '../types';

describe('LABLYTICS safety wording & UI primitives', () => {
  it('renders the mandatory non-diagnostic disclaimer verbatim', () => {
    render(<DisclaimerBanner />);
    expect(screen.getByRole('note')).toHaveTextContent(MEDICAL_DISCLAIMER);
  });

  it('uses neutral non-diagnostic range labels', () => {
    render(
      <>
        <StatusBadge status="NO_RANGE_PROVIDED" />
        <StatusBadge status="ABOVE_REPORT_RANGE" />
        <StatusBadge status="NEEDS_REVIEW" />
      </>
    );
    expect(screen.getByText('No Range Printed')).toBeInTheDocument();
    expect(screen.getByText('Above Report Range')).toBeInTheDocument();
    expect(screen.getByText('Needs Review')).toBeInTheDocument();
  });

  it('renders landing page without prohibited diagnostic terminology', () => {
    const { container } = render(
      <I18nProvider>
        <BrowserRouter>
          <LandingPage />
        </BrowserRouter>
      </I18nProvider>
    );
    const text = container.textContent || '';
    expect(text).toContain(MEDICAL_DISCLAIMER);
    expect(text).not.toMatch(/disease detected|cancer risk|diabetic|prescribe|dosage/i);
  });
});
