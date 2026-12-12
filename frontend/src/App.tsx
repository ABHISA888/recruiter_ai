import React, { useState, useEffect, useCallback, useRef } from 'react';
import { AnimatePresence, MotionConfig, motion } from 'framer-motion';
import IntroAnimation from './components/IntroAnimation';
import Navbar from './components/Navbar';
import Hero from './components/Hero';
import AISimulator from './components/AISimulator';
import ResumeParserDemo from './components/ResumeParserDemo';
import Flowcharts from './components/Flowcharts';
import ROICalculator from './components/ROICalculator';
import Metrics from './components/Metrics';
import Integrations from './components/Integrations';
import Testimonials from './components/Testimonials';
import FAQ from './components/FAQ';
import CTA from './components/CTA';
import Footer from './components/Footer';
import SampleDemoModal from './components/SampleDemoModal';
import DemoStatusModal from './components/DemoStatusModal';
import ResumeReviewWorkspace from './components/ResumeReviewWorkspace';
import { isLocalPracticeMode } from './utils/practiceMode';

type ModalKind = 'sample' | 'status' | null;

const getPrefersReducedMotion = (): boolean =>
  typeof window !== 'undefined' &&
  typeof window.matchMedia === 'function' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const scrollToHashTarget = (hash: string, updateUrl = true) => {
  if (!hash || !hash.startsWith('#')) return;
  const behavior: ScrollBehavior = getPrefersReducedMotion() ? 'auto' : 'smooth';

  if (updateUrl && window.location.hash !== hash) {
    window.history.pushState(null, '', hash);
  }

  if (hash === '#top') {
    window.scrollTo({ top: 0, behavior });
    return;
  }

  const targetId = hash.slice(1);
  const target = document.getElementById(targetId);
  if (target) {
    target.scrollIntoView({ behavior, block: 'start' });
  }
};

interface MainLandingProps {
  onNavigateHash: (hash: string) => void;
  onOpenSample: () => void;
  onOpenDemoStatus: () => void;
  onOpenPractice: () => void;
  onSessionResumeFound: () => void;
  practiceModeEnabled: boolean;
  isPracticeOpen: boolean;
  menuButtonRef: React.RefObject<HTMLButtonElement | null>;
  isModalOpen: boolean;
}

const MainLanding: React.FC<MainLandingProps> = ({
  onNavigateHash,
  onOpenSample,
  onOpenDemoStatus,
  onOpenPractice,
  onSessionResumeFound,
  practiceModeEnabled,
  isPracticeOpen,
  menuButtonRef,
  isModalOpen,
}) => {
  useEffect(() => {
    const initialHash = window.location.hash;
    if (!initialHash) return;

    const rafId = requestAnimationFrame(() => {
      scrollToHashTarget(initialHash, false);
    });
    const timerId = setTimeout(() => {
      scrollToHashTarget(initialHash, false);
    }, 150);

    return () => {
      cancelAnimationFrame(rafId);
      clearTimeout(timerId);
    };
  }, []);

  return (
    <motion.div
      key="main-content"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.5 }}
    >
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-[120] focus:px-4 focus:py-2 focus:rounded-full focus:bg-white focus:text-black focus:font-bold"
      >
        Skip to main content
      </a>

      <Navbar
        showContent={true}
        onNavigateHash={onNavigateHash}
        onOpenSample={onOpenSample}
        onOpenDemoStatus={onOpenDemoStatus}
        menuButtonRef={menuButtonRef}
        isModalOpen={isModalOpen}
        practiceModeEnabled={practiceModeEnabled}
        onOpenPractice={onOpenPractice}
      />

      <main id="main-content">
        {/* Staggered entry for page sections */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2 }}
        >
          <Hero
            onOpenSample={onOpenSample}
            onSeeHowItWorks={() => onNavigateHash('#process')}
            practiceModeEnabled={practiceModeEnabled}
            onOpenPractice={onOpenPractice}
          />
        </motion.div>

        {practiceModeEnabled && (
          <ResumeReviewWorkspace
            isOpen={isPracticeOpen}
            onRequestOpen={onSessionResumeFound}
          />
        )}

        {/* Feature 3: Live AI Simulation */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <AISimulator />
        </motion.div>

        {/* Feature: Holographic Resume Parser */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <ResumeParserDemo />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <Flowcharts />
        </motion.div>

        {/* Feature 2: ROI Calculator */}
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <ROICalculator />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <Metrics />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <Integrations />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <Testimonials />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <FAQ />
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 30 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, margin: '-100px' }}
          transition={{ duration: 0.8 }}
        >
          <CTA
            onOpenSample={onOpenSample}
            onOpenDemoStatus={onOpenDemoStatus}
            practiceModeEnabled={practiceModeEnabled}
            onOpenPractice={onOpenPractice}
          />
        </motion.div>
      </main>

      <Footer
        onNavigateHash={onNavigateHash}
        onOpenSample={onOpenSample}
        onOpenDemoStatus={onOpenDemoStatus}
      />
    </motion.div>
  );
};

interface AppProps {
  practiceModeEnabled?: boolean;
}

const App: React.FC<AppProps> = ({ practiceModeEnabled: practiceModeOverride }) => {
  const practiceModeEnabled = practiceModeOverride ?? isLocalPracticeMode();
  const [loading, setLoading] = useState(true);
  const [activeModal, setActiveModal] = useState<ModalKind>(null);
  const [isPracticeOpen, setIsPracticeOpen] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement | null>(null);

  // Prevent scroll during intro loading
  useEffect(() => {
    if (loading) {
      document.body.style.overflow = 'hidden';
    } else if (!activeModal) {
      document.body.style.overflow = 'unset';
    }
  }, [loading, activeModal]);

  useEffect(() => {
    const handleHashChange = () => {
      if (!loading && window.location.hash) {
        scrollToHashTarget(window.location.hash, false);
      }
    };
    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, [loading]);

  const handleNavigateHash = useCallback((hash: string) => {
    scrollToHashTarget(hash, true);
  }, []);

  const handleCloseModal = useCallback(() => {
    setActiveModal(null);
  }, []);

  const handleReturnHome = useCallback(() => {
    setActiveModal(null);
    requestAnimationFrame(() => {
      scrollToHashTarget('#top', true);
    });
  }, []);

  const handleViewWorkflow = useCallback(() => {
    setActiveModal(null);
    requestAnimationFrame(() => {
      scrollToHashTarget('#process', true);
    });
  }, []);

  const handleOpenPractice = useCallback(() => {
    setActiveModal(null);
    setIsPracticeOpen(true);
    requestAnimationFrame(() => {
      scrollToHashTarget('#practice-review', true);
    });
  }, []);

  const handleSessionResumeFound = useCallback(() => {
    setIsPracticeOpen(true);
  }, []);

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-black text-white selection:bg-blue-500/30 font-sans overflow-x-hidden">
        <AnimatePresence mode="wait">
          {loading ? (
            <IntroAnimation key="intro" onComplete={() => setLoading(false)} />
          ) : (
            <MainLanding
              onNavigateHash={handleNavigateHash}
              onOpenSample={() => setActiveModal('sample')}
              onOpenDemoStatus={() => setActiveModal('status')}
              onOpenPractice={handleOpenPractice}
              onSessionResumeFound={handleSessionResumeFound}
              practiceModeEnabled={practiceModeEnabled}
              isPracticeOpen={isPracticeOpen}
              menuButtonRef={menuButtonRef}
              isModalOpen={activeModal !== null}
            />
          )}
        </AnimatePresence>

        <SampleDemoModal
          isOpen={activeModal === 'sample'}
          onClose={handleCloseModal}
          onReturnHome={handleReturnHome}
          fallbackFocusRef={menuButtonRef}
        />

        <DemoStatusModal
          isOpen={activeModal === 'status'}
          onClose={handleCloseModal}
          onOpenSample={() => setActiveModal('sample')}
          onViewWorkflow={handleViewWorkflow}
          practiceModeEnabled={practiceModeEnabled}
          onOpenPractice={handleOpenPractice}
          fallbackFocusRef={menuButtonRef}
        />
      </div>
    </MotionConfig>
  );
};

export default App;
